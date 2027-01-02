/**
 * 정산 대시보드 · 탭 "설치 시공비" — ② 시공비 직접 고치기 창(설계서 §5.1.7 · §5.1.8 · §5.6.2 2-C · 시안 429~465줄 · 1097~1152줄).
 *
 * 품목 줄은 '단가 · 자수 바꾸기'(품목 자수 ÷ 나눌 사람 수 × 1자 단가) 또는 '금액 직접 넣기'로 고친다. 나눈 몫(소수 둘째 자리)을 자수로 보낸다(12-15). 운임 · 5자 채움은 금액으로만 고친다.
 * 고치면 그 줄에 '직접 고침' 표시와 원래 금액이 남고, [자동으로 되돌리기]는 고친 입력을 무효로 돌린다.
 * 까닭은 꼭 적는다 — 까닭이 비면 [저장]이 막힌다. 이미 고친 줄을 다시 고치면 앞 입력을 같이 무효로 돌린다(replaces — 한 번에 처리).
 * 품목 줄 · 확정은 넣을 때의 품목 이름 · 자수(snapshot)를 같이 보낸다 — 뒤에 품목이 바뀌면 서버가 '짝 잃은 고침'으로 올린다.
 * 새 금액 · 차이는 보여 주기만 하는 미리 보기다. 저장되는 금액은 서버가 셈한다.
 * 같이 시공한 품목 줄(line.co_workers)은 아무도 안 고쳤으면 같이 한 분 줄도 똑같이 넣고(together FIRST — 안내 한 줄),
 * 누가 고친 뒤면 '같이 시공한 사람도 똑같이'(ALL) / '이 사람만'(ONE)을 꼭 고르게 한다(12-15 사장님 결정). 묶음은 서버가 다시 찾는다.
 * 하루 운임도 같은 집을 같이 시공한 분(하루의 freight_with)에게 같은 규칙으로 넣는다(12-29 사장님).
 * 같이 시공한 분 운임이 그대로 남는 때(그날 간 집이 다름 · 되돌리기 · 두 분 체크로 잠김)는 창에 한 줄씩 알린다(12-29 사장님).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var TITLES = { ITEM: '시공비 직접 고치기', FREIGHT: '운임 직접 고치기', FILL: '5자 채움 직접 고치기' };

  function radio(name, value, text, checked) {
    var l = el('label', 's-ip-mode'), r = el('input');
    r.type = 'radio'; r.name = name; r.value = value; r.checked = !!checked;
    return add(l, r, el('span', '', text));
  }

  function needMoney(text, label) {
    var v = P.parseWon(text);
    if (v === null || Number.isNaN(v)) throw new Error(label + '을 0 이상의 숫자로 적어 주세요.');
    return v;
  }

  /** 자수를 소수 둘째 자리까지(4.65 → "4.65", 5 → "5.0"). 첫째 자리로 줄이면 "4.7자 × 10,000원 = 46,500원"처럼 곱이 안 맞아 보인다. */
  P.unitsExact = function (v) {
    var n = Number(v);
    if (v === null || v === undefined || v === '' || !isFinite(n)) return '—';
    var t = n.toFixed(2);
    return t.charAt(t.length - 1) === '0' ? t.slice(0, -1) : t;
  };

  /** 같이 시공한 다른 분들([{worker, override_entry_id}])과, 그 묶음에 이미 고친 줄이 있는지. */
  function coInfo(o) {
    var from = o.target === 'ITEM' ? o.line && o.line.co_workers : o.mates, co = Array.isArray(from) ? from : [];
    var fixed = co.length > 0 && (!!o.entryId || co.some(function (c) { return !!c.override_entry_id || !!c.locked; }));
    return { list: co, fixed: fixed, names: namesOf(co), locked: namesOf(co.filter(function (c) { return c.locked; })), what: o.target === 'ITEM' ? '줄' : '운임' };
  }
  function namesOf(co) { return co.map(function (c) { return c.worker; }).join(', '); }

  /** 운임을 되돌려도 고친 그대로 남는 같이 시공한 분 안내. 없으면 빈 글(내역 창 [⋯]의 되돌리기도 쓴다). */
  P.keptFreight = function (mates) {
    var kept = namesOf((mates || []).filter(function (c) { return c.override_entry_id; }));
    return kept ? kept + ' 님 운임은 고친 그대로 남으니, 필요하면 따로 되돌려 주세요.' : '';
  };

  /** 이 운임을 고치거나 되돌려도 같이 시공한 분 운임은 그대로인 때의 안내 줄들. */
  function mateNotes(o, co) {
    if (o.target !== 'FREIGHT') return [];
    var apart = (o.apart || []).join(', '), out = [];
    var kept = o.entryId ? P.keptFreight(co.list) : '';
    if (co.locked) out.push(co.locked + ' 님 줄은 두 분이 체크해 잠겨 있습니다. 같이 고치려면 ' + co.locked + ' 님 줄의 [확인 풀기]를 먼저 눌러 주세요.');
    if (apart) out.push('같이 시공한 ' + apart + ' 님은 그날 간 집이 달라 운임을 따로 계산합니다. 여기서 고쳐도 ' + apart + ' 님 운임은 바뀌지 않습니다.');
    if (kept) out.push('[자동으로 되돌리기]는 ' + o.person.worker + ' 님 운임만 되돌립니다. ' + kept);
    return out;
  }

  function signed(n) { return (n > 0 ? '+' : n < 0 ? '−' : '') + won(Math.abs(n)) + '원'; }

  /** 창 위 현장 상자 두 줄 — 날짜 · 주문 · 고객 · 품목 / 시공자. */
  function contextLines(o) {
    var line = o.line, head = P.shortDay(o.day) + '(' + P.weekday(o.day) + ')', rest = [];
    if (line) {
      rest.push('주문 #' + line.order_id);
      if (line.customer_name) rest.push(line.customer_name);   // 사무실 화면에만 오는 칸(없으면 건너뜀)
      rest.push(line.item_name || '품목');
    }
    return [{ b: head, t: rest.length ? ' · ' + rest.join(' · ') : '' },
      '시공자 ' + o.person.worker + (line ? '' : ' · 이 금액은 그날 하루에 한 번 붙습니다')];
  }

  /** 자동 계산 상자의 셈 글(보여 주기만). 고친 줄은 단가가 바뀌었을 수 있어 셈 글을 빼고 금액만 둔다. */
  function autoText(o) {
    var line = o.line;
    if (o.target !== 'ITEM') return o.autoNote || '';
    if (line.overridden || line.units == null || line.unit_price == null) return '';
    return P.unitsExact(line.units) + '자 × ' + won(line.unit_price) + '원 =';
  }

  /** 창을 열 때 채울 품목 자수(나누기 전)와 사람 수. 이미 자수를 고친 줄은 고친 몫 × 사람 수가 품목 자수와 맞을 때만 그 사람 수를 쓴다. */
  function splitStart(line) {
    var whole = Number(line.item_units), share = Number(line.share), units = Number(line.units);
    var all = Number(line.shared_units), mates = Number(line.shared_people);   // 고친 뒤의 나누기 전 자수와 사람 수
    if (mates > 1 && Math.abs(all / mates - units) < 0.01) return { whole: all, n: mates };
    var n = share > 0 && whole > 0 ? Math.max(1, Math.round(whole / share)) : 1;
    if (!(whole > 0) || !(units >= 0)) return { whole: line.units, n: 1 };
    if (Math.abs(units * n - whole) < 0.02) return { whole: whole, n: n };
    var m = units > 0 ? Math.round(whole / units) : 0;
    return m >= 1 && Math.abs(units * m - whole) < 0.02 ? { whole: whole, n: m } : { whole: units, n: 1 };
  }
  /** 나눈 몫(소수 둘째 자리 — 서버가 받는 자리). 칸이 비었거나 사람 수가 1 미만이면 NaN. */
  function perPerson(f) {
    var u = P.parseNum(f.units.value), n = P.parseNum(f.people.value);
    if (u === null || n === null || Number.isNaN(u) || Number.isNaN(n) || n < 1 || Math.floor(n) !== Number(n)) return NaN;
    return Math.round(Number(u) / Number(n) * 100) / 100;
  }

  /**
   * 고치기 창. o = { target, person, day, line?, auto, current, entryId, mode, autoNote? } — line 은 품목 줄(target 'ITEM')일 때만.
   * entryId 가 있으면 이미 고친 것이다(고치면 앞 입력을 replaces 로, 되돌리기는 그 입력을 무효로).
   */
  function openFix(ctx, o) {
    var f = {}, line = o.line, isItem = o.target === 'ITEM';
    var zeroUnits = isItem && Number(line.units) === 0;   // 자수 0 인 줄은 금액 고치기를 보이지 않는다(자수 · 단가로만)
    var hasAuto = o.auto !== null && o.auto !== undefined && o.auto !== '';
    var co = coInfo(o);
    function together() {
      if (!co.list.length) return '';
      if (!co.fixed) return 'FIRST';
      var r = f.together ? f.together.querySelector('input:checked') : null;
      return r ? r.value : '';
    }
    function mode() {
      if (!isItem) return 'AMOUNT';
      if (zeroUnits) return 'RATE_UNITS';
      var r = f.modes ? f.modes.querySelector('input:checked') : null;
      return r ? r.value : 'RATE_UNITS';
    }
    /** 미리 보기 금액. 칸이 비었거나 숫자가 아니면 NaN. */
    function preview() {
      if (mode() === 'RATE_UNITS') {
        var u = perPerson(f), r = P.parseWon(f.rate.value);
        if (r === null || Number.isNaN(u) || Number.isNaN(r)) return NaN;
        return Math.round(u * r);
      }
      var a = P.parseWon(f.amount.value);
      return a === null ? NaN : a;
    }
    function blockText(amt) {
      if (co.fixed && !together()) return '같이 시공한 분 ' + co.what + '도 똑같이 넣을지, 이 사람만 고칠지 먼저 골라 주세요.';
      if (co.locked && together() === 'ALL') return co.locked + ' 님 줄이 잠겨 있어 같이 고칠 수 없습니다. [확인 풀기]를 먼저 누르거나 \'이 사람만\'을 골라 주세요.';
      if (!f.reason.value.trim()) return '고친 까닭을 한 줄 적어 주세요. 까닭이 있어야 저장할 수 있습니다.';
      if (!isFinite(amt)) return mode() === 'RATE_UNITS' ? '1자 단가와 자수는 0 이상, 나눌 사람 수는 1 이상의 정수로 넣어 주세요.' : '금액을 0원 이상으로 넣어 주세요.';
      if (mode() === 'AMOUNT' && hasAuto && amt === Number(o.auto)) {
        return o.entryId ? '원래 금액과 같습니다. 자동 계산으로 돌리려면 [자동으로 되돌리기]를 누르세요.' : '원래 금액과 같습니다. 바꿀 금액을 넣어 주세요.';
      }
      return '';
    }
    function refresh() {
      var rate = mode() === 'RATE_UNITS', amt = preview();
      if (f.rateWrap) f.rateWrap.hidden = !rate;
      f.amountWrap.hidden = rate;
      var per = f.units ? perPerson(f) : NaN, ppl = f.people ? f.people.value.trim() || '1' : '1';   // 나눌 사람 칸은 품목 창에만 — 운임 · 채움 창은 없다
      if (f.calc) f.calc.textContent = (f.units.value.trim() || '0') + '자' + (ppl === '1' ? '' : ' ÷ ' + ppl + '명 = ' + (isFinite(per) ? P.unitsExact(per) + '자' : '—'))
        + ' × ' + won(P.parseWon(f.rate.value) || 0) + '원 = ' + (isFinite(amt) ? won(amt) + '원' : '—');
      f.newAmt.textContent = isFinite(amt) ? won(amt) + '원' : '—';
      f.diff.textContent = isFinite(amt) && hasAuto ? signed(amt - Number(o.auto)) : '—';
      var m = blockText(amt);
      f.need.textContent = m;
      return m;
    }
    P.openDialog(ctx, {
      title: TITLES[o.target],
      sub: contextLines(o),
      okText: '저장',
      altText: o.entryId ? '자동으로 되돌리기' : '',
      build: function (body) {
        add(body, add(el('div', 's-ip-autobox'), el('b', '', '자동 계산'), el('span', 's-ip-autobox-t', autoText(o)),
          el('span', 's-ip-autobox-a', hasAuto ? won(o.auto) + '원' : '없음')));
        if (zeroUnits) add(body, el('p', 's-ip-hint', '자수가 0이라 금액으로 바로 고칠 수 없습니다. 1자 단가와 자수를 적어 주세요.'));
        if (isItem && !zeroUnits) {
          var m0 = o.mode === 'AMOUNT' ? 'AMOUNT' : 'RATE_UNITS';
          f.modes = add(el('div', 's-ip-modes'), radio('ip-ov-mode', 'RATE_UNITS', '단가 · 자수 바꾸기', m0 === 'RATE_UNITS'),
            radio('ip-ov-mode', 'AMOUNT', '금액 직접 넣기', m0 === 'AMOUNT'));
          add(body, P.field('고치는 방법', f.modes));
        }
        if (isItem) {
          var st = splitStart(line);
          f.rate = P.input('num', line.unit_price, ''); f.units = P.input('num', st.whole, ''); f.people = P.input('num', st.n, '');
          f.calc = P.fieldHelp('');
          f.rateWrap = add(el('div', 's-ip-fld s-ip-fld--pair'),
            add(el('div', 's-ip-fld-cols'), P.field('1자 단가 (원)', f.rate), P.field('자수 (나누기 전)', f.units), P.field('나눌 사람 수', f.people)), f.calc);
          body.appendChild(f.rateWrap);
        }
        if (co.list.length && !co.fixed) add(body, el('p', 's-ip-hint', '같이 시공한 ' + co.names + ' 님 ' + co.what + '도 똑같이 바뀝니다.'));
        if (co.fixed) {
          f.together = add(el('div', 's-ip-modes'), radio('ip-ov-together', 'ALL', '같이 시공한 사람도 똑같이', false),
            radio('ip-ov-together', 'ONE', '이 사람만', false));
          add(body, P.field('같이 시공한 ' + co.names + ' 님 ' + co.what, f.together));
        }
        mateNotes(o, co).forEach(function (text) { add(body, el('p', 's-ip-hint', text)); });
        f.amount = P.input('num', o.current, '');
        f.amountWrap = P.field('금액 (원)', f.amount);
        f.reason = P.textarea('', '예) 계단이 좁아 2시간 더 걸림 — 기사님과 통화 확인');
        f.need = P.fieldHelp('', true);
        var reasonWrap = P.field('고친 까닭 (꼭 적어야 저장됩니다)', f.reason);
        reasonWrap.appendChild(f.need);
        f.newAmt = el('span', 's-ip-amtbox-a', '—');
        f.diff = el('b', '', '—');
        add(body, f.amountWrap, reasonWrap,
          add(el('div', 's-ip-amtbox'), el('span', 's-ip-amtbox-l', '새 금액'), f.newAmt),
          add(el('div', 's-ip-difrow'), '원래 금액 ', el('b', '', hasAuto ? won(o.auto) + '원' : '없음'), ' · 차이 ', f.diff),
          add(el('div', 's-ip-logbox'),
            o.entryId ? el('p', '', '이미 고친 줄입니다. 새로 저장하면 앞에 고친 것을 바꿉니다.') : null,
            el('p', '', '고친 금액은 이 줄에 \'직접 고침\'으로 남고, 원래 금액도 같이 보입니다.')));
      },
      onInput: refresh,
      check: refresh,
      onOk: async function () {
        var reason = f.reason.value.trim();
        if (!reason) throw new Error('고친 까닭을 적어 주세요.');
        var payload = { kind: 'OVERRIDE', work_date: o.day, worker_name: o.person.worker, override_target: o.target,
          override_mode: mode(), auto_amount: o.auto, reason: reason };
        if (o.entryId) payload.replaces = o.entryId;
        var tg = together();
        if (co.fixed && !tg) throw new Error('같이 시공한 분 ' + co.what + '도 똑같이 넣을지, 이 사람만 고칠지 골라 주세요.');
        if (tg) payload.together = tg;
        if (isItem) {
          Object.assign(payload, { order_id: line.order_id, item_ref: line.item_ref,
            snapshot: { item_name: line.item_name, item_units: line.item_units } });
        }
        if (payload.override_mode === 'RATE_UNITS') {
          var u = perPerson(f);
          if (Number.isNaN(u)) throw new Error('자수는 숫자로, 나눌 사람 수는 1 이상의 정수로 적어 주세요.');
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
      var note = fr ? (d.far_km != null ? '가장 먼 현장 ' + d.far_km + 'km → 운임표대로 =' : '운임표대로 =')
        : '그날 ' + P.units(d.units) + '자 → ' + (P.dayMinText ? P.dayMinText(d) : '5자') + '까지 채움 =';
      openFix(ctx, { target: target, person: person, day: d.day, auto: fr ? d.freight_auto : d.fill_auto,
        current: fr ? d.freight : d.fill, entryId: fr ? d.freight_entry_id : d.fill_entry_id, mode: 'AMOUNT', autoNote: note, mates: fr ? d.freight_with : null, apart: fr ? d.freight_apart : null });
    });
  };

  /** 다른 창(내역 창 금액 누르기 · 확인 필요 카드)이 단추 없이 바로 여는 길. o 는 openFix 와 같다. */
  P.openFix = openFix;

  P.override = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
