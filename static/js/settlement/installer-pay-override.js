/**
 * 정산 대시보드 · 탭 "설치 시공비" — ② 시공비 고치기 창(설계서 §5.1.7 · §5.1.8 · §5.6.2 2-C).
 *
 * 품목 줄은 금액으로 직접 고치거나 자수 × 1자 단가로 고친다. 운임 · 5자 채움은 금액으로만 고친다.
 * 고치면 그 줄에 '직접 고침' 표시와 원래 금액이 남고, [자동으로 되돌리기]는 고친 입력을 무효로 돌린다.
 * 까닭은 꼭 적는다. 이미 고친 줄을 다시 고치면 앞 입력을 같이 무효로 돌린다(replaces — 한 번에 처리).
 * 품목 줄 · 확정은 넣을 때의 품목 이름 · 자수(snapshot)를 같이 보낸다 — 뒤에 품목이 바뀌면 서버가 '짝 잃은 고침'으로 올린다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var TARGET_NAMES = { ITEM: '이 줄 시공비', FREIGHT: '하루 운임', FILL: '5자 채움' };

  function radio(name, value, text, checked) {
    var l = el('label', 's-ip-chk'), r = el('input');
    r.type = 'radio'; r.name = name; r.value = value; r.checked = !!checked;
    return add(l, r, ' ' + text);
  }

  function needMoney(text, label) {
    var v = P.parseWon(text);
    if (v === null || Number.isNaN(v)) throw new Error(label + '을 0 이상의 숫자로 적어 주세요.');
    return v;
  }

  /**
   * 고치기 창. o = { target, person, day, line?, auto, current, entryId, mode } — line 은 품목 줄(target 'ITEM')일 때만.
   * entryId 가 있으면 이미 고친 것이다(고치면 앞 입력을 replaces 로, 되돌리기는 그 입력을 무효로).
   */
  function openFix(ctx, o) {
    var f = {}, line = o.line, isItem = o.target === 'ITEM';
    var zeroUnits = isItem && Number(line.units) === 0;   // 자수 0 인 줄은 금액 고치기를 보이지 않는다(자수 · 단가로만)
    var what = isItem ? (line.item_name || '품목') + ' (주문 #' + line.order_id + ')' : TARGET_NAMES[o.target];
    P.openDialog(ctx, {
      title: TARGET_NAMES[o.target] + ' 고치기',
      sub: o.person.worker + ' · ' + P.shortDay(o.day) + ' · ' + what,
      okText: '고친 금액 저장',
      altText: o.entryId ? '자동으로 되돌리기' : '',
      build: function (body) {
        add(body, el('p', 's-ip-hint', '자동으로 셈한 금액은 ' + (o.auto == null ? '없음' : won(o.auto) + '원') + '입니다.'
          + (o.current == null ? '' : ' 지금 보이는 금액은 ' + won(o.current) + '원입니다.')));
        f.amount = P.input('num', o.current, '');
        f.amountRow = P.field('고칠 금액', f.amount, '원');
        if (isItem) {
          f.units = P.input('num', line.units, ''); f.rate = P.input('num', line.unit_price, '');
          f.rateRow = add(el('div', 's-ip-srow'), el('span', 's-ip-lbl s-ip-lbl--dlg', '자수 × 1자 단가'), f.units, el('span', 's-ip-unit', '자 ×'), f.rate, el('span', 's-ip-unit', '원'));
          if (zeroUnits) {
            add(body, el('p', 's-ip-hint', '자수가 0이라 금액으로 바로 고칠 수 없습니다. 자수와 1자 단가를 적어 주세요.'));
          } else {
            var modes = add(el('div', 's-ip-srow'), el('span', 's-ip-lbl s-ip-lbl--dlg', '고치는 방식'),
              radio('ip-ov-mode', 'AMOUNT', '금액으로 직접', o.mode !== 'RATE_UNITS'), radio('ip-ov-mode', 'RATE_UNITS', '자수 × 단가로', o.mode === 'RATE_UNITS'));
            body.appendChild(modes);
            modes.addEventListener('change', sync);
          }
        }
        f.reason = P.input('text', '', '꼭 적어 주세요');
        f.reason.classList.add('s-ip-in--wide');
        add(body, f.amountRow, f.rateRow, P.field('까닭', f.reason),
          el('p', 's-ip-hint', '고친 금액은 이 줄에 \'직접 고침\'으로 남고, 원래 금액도 같이 보입니다.'));
        sync();
      },
      onOk: async function () {
        var reason = f.reason.value.trim();
        if (!reason) throw new Error('고친 까닭을 적어 주세요.');
        var payload = { kind: 'OVERRIDE', work_date: o.day, worker_name: o.person.worker, override_target: o.target,
          override_mode: mode(), auto_amount: o.auto, reason: reason };
        if (o.entryId) payload.replaces = o.entryId;
        if (isItem) {
          Object.assign(payload, { order_id: line.order_id, item_ref: line.item_ref,
            snapshot: { item_name: line.item_name, item_units: line.item_units } });
        }
        if (payload.override_mode === 'RATE_UNITS') {
          var u = P.parseNum(f.units.value);
          if (u === null || Number.isNaN(u)) throw new Error('자수를 숫자로 적어 주세요.');
          Object.assign(payload, { override_units: u, override_rate: needMoney(f.rate.value, '1자 단가') });
        } else {
          payload.amount = needMoney(f.amount.value, '금액');
        }
        await P.request('POST', ctx.urls.entries, payload);
      },
      onAlt: async function () {
        var reason = f.reason.value.trim();
        if (!reason) throw new Error('되돌리는 까닭을 적어 주세요.');
        await P.request('POST', ctx.urls.entries + '/' + o.entryId + '/void', { reason: reason });
      },
    });
    function mode() {
      if (zeroUnits) return 'RATE_UNITS';
      var r = isItem ? document.querySelector('[data-settlement-ip-dbackdrop] input[name="ip-ov-mode"]:checked') : null;
      return r ? r.value : 'AMOUNT';
    }
    function sync() {
      var rate = mode() === 'RATE_UNITS';
      f.amountRow.hidden = rate;
      if (f.rateRow) f.rateRow.hidden = !rate;
    }
  }

  function fixButton(text, handler, cls) {
    var b = el('button', 's-ops-btn s-ops-btn--xs ' + (cls || ''), text);
    b.type = 'button';
    b.addEventListener('click', handler);
    return b;
  }

  /** 품목 줄 끝의 [고치기]. */
  P.lineFixButton = function (ctx, person, day, line) {
    return fixButton('고치기', function () {
      openFix(ctx, { target: 'ITEM', person: person, day: day, line: line, auto: line.auto_amount, current: line.amount,
        entryId: line.override_entry_id, mode: line.override_mode });
    });
  };

  /** 하루 칸의 운임 · 5자 채움 [고치기]. target: 'FREIGHT' | 'FILL'. */
  P.dayFixButton = function (ctx, person, d, target) {
    var fr = target === 'FREIGHT';
    return fixButton(fr ? '운임 고치기' : '채움 고치기', function () {
      openFix(ctx, { target: target, person: person, day: d.day, auto: fr ? d.freight_auto : d.fill_auto,
        current: fr ? d.freight : d.fill, entryId: fr ? d.freight_entry_id : d.fill_entry_id, mode: 'AMOUNT' });
    });
  };

  P.override = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
