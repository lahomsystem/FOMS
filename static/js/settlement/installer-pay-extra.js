/**
 * 정산 대시보드 · 탭 "설치 시공비" — ② 추가 금액 창(설계서 §5.1.5 · §5.6.2 2-C).
 *
 * 하루 · 한 사람에게 더 드릴 돈을 넣는다. 설정의 '추가 항목'을 고르면 수량 × 단가를 서버가 셈하고,
 * '금액을 그때그때 적음' 항목이나 '직접 적기'면 금액을 적는다. 넣은 줄은 [빼기]로 무효로 돌린다(까닭 필수).
 * 돈 셈은 서버가 한다 — 여기서는 칸을 모아 보낼 뿐이다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  /** 그날에 맞는 단가 묶음의 추가 항목 · AS 항목. 설정 창과 같은 GET /settings 를 읽는다(창을 열 때마다 새로). */
  P.loadCatalog = async function (ctx, day) {
    var res = await P.request('GET', ctx.urls.settings);
    var versions = ((res.data || {}).settings || {}).price_versions || [];
    var pick = null;
    versions.forEach(function (v) { if (String(v.effective_date) <= String(day) && (!pick || v.effective_date >= pick.effective_date)) pick = v; });
    if (!pick && versions.length) pick = versions[0];
    return { extras: (pick && pick.extras) || [], as_items: (pick && pick.as_items) || [] };
  };

  function hideRow(node, hidden) { node.hidden = !!hidden; }

  P.openExtra = async function (ctx, person, day) {
    var cat;
    try {
      cat = await P.loadCatalog(ctx, day);
    } catch (err) {
      cat = { extras: [], as_items: [] };   // 설정을 못 읽어도 '직접 적기'는 된다
    }
    var f = {};
    P.openDialog(ctx, {
      title: '추가 금액 넣기',
      sub: person.worker + ' · ' + P.shortDay(day) + ' (' + P.weekday(day) + ')',
      okText: '추가 금액 저장',
      build: function (body) {
        f.item = el('select', 's-ip-in s-ip-in--text');
        cat.extras.forEach(function (x, i) { var o = el('option', '', x.label + (x.free_amount ? ' (금액을 그때 적음)' : ' (' + won(x.unit_price) + '원)')); o.value = String(i); f.item.appendChild(o); });
        var own = el('option', '', '직접 적기'); own.value = 'own'; f.item.appendChild(own);
        f.qty = P.input('num', '1', ''); f.amount = P.input('num', '', ''); f.order = P.input('num', '', '주문 번호'); f.memo = P.input('text', '', '메모');
        f.rows = { qty: P.field('수량', f.qty, '개'), amount: P.field('금액', f.amount, '원') };
        add(body, P.field('항목', f.item), f.rows.qty, f.rows.amount, P.field('주문 번호(선택)', f.order), P.field('메모(선택)', f.memo),
          el('p', 's-ip-hint', '설정의 항목을 고르면 수량 × 단가를 저장할 때 서버가 계산합니다. 빼는 금액은 넣을 수 없습니다.'));
        function sync() {
          var x = f.item.value === 'own' ? null : cat.extras[Number(f.item.value)];
          hideRow(f.rows.qty, !x || x.free_amount);
          hideRow(f.rows.amount, !!x && !x.free_amount);
        }
        f.item.addEventListener('change', sync);
        f.item.value = cat.extras.length ? '0' : 'own';
        sync();
      },
      onOk: async function () {
        var x = f.item.value === 'own' ? null : cat.extras[Number(f.item.value)];
        var payload = { kind: 'EXTRA', work_date: day, worker_name: person.worker, reason: f.memo.value.trim() || null };
        var oid = P.parseWon(f.order.value);
        if (Number.isNaN(oid)) throw new Error('주문 번호는 숫자로 적어 주세요.');
        if (oid !== null) payload.order_id = oid;
        if (x && !x.free_amount) {
          var qty = P.parseNum(f.qty.value);
          if (qty === null || Number.isNaN(qty)) throw new Error('수량을 숫자로 적어 주세요.');
          Object.assign(payload, { extra_key: x.key, qty: qty, unit_price: x.unit_price });
        } else {
          var amount = P.parseWon(f.amount.value);
          if (amount === null || Number.isNaN(amount)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
          payload.amount = amount;
          if (x) payload.extra_key = x.key;
        }
        try {
          await P.request('POST', ctx.urls.entries, payload);
        } catch (err) {
          if (err.status !== 409) throw err;
          await ctx.reload();   // 같은 값이 막 들어간 것 — 화면을 새로 읽고 알린다
          throw new Error('이미 넣었습니다. 화면을 새로 읽었습니다.');
        }
      },
    });
  };

  /** 하루 칸 아래 '추가 금액' 줄들 + [추가 금액] 단추. 마감한 달이면 단추 없이 줄만. */
  P.extraBlock = function (ctx, person, day) {
    var box = el('div', 's-ip-extras');
    (day.extras || []).forEach(function (x) {
      var line = el('span', 's-ip-extra');
      add(line, P.chip('추가 금액', 'org'), ' ' + won(x.amount) + '원' + (x.order_id ? ' (주문 #' + x.order_id + ')' : '') + ' ');
      if (x.entry_id) {
        var b = el('button', 's-ops-btn s-ops-btn--xs', '빼기');
        b.type = 'button';
        b.addEventListener('click', function () {
          P.askReason(ctx, {
            title: '추가 금액 빼기', sub: person.worker + ' · ' + P.shortDay(day.day) + ' · ' + won(x.amount) + '원', okText: '빼기',
            run: function (reason) { return P.request('POST', ctx.urls.entries + '/' + x.entry_id + '/void', { reason: reason }); },
          });
        });
        line.appendChild(b);
      }
      box.appendChild(line);
    });
    var add1 = el('button', 's-ops-btn s-ops-btn--xs', '+ 추가 금액');
    add1.type = 'button';
    add1.addEventListener('click', function () { P.openExtra(ctx, person, day.day); });
    box.appendChild(add1);
    return box;
  };

  P.extra = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
