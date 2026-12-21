/**
 * 정산 대시보드 · 탭 "설치 시공비" — ② 추가 금액 창(설계서 §5.1.5 · §5.6.2 2-C · 시안 396~426줄 · 1073~1095줄).
 *
 * 하루 · 한 사람에게 더 드릴 돈을 넣는다. 설정의 '추가 항목'을 고르면 개수 × 단가를 서버가 셈하고,
 * '금액을 그때그때 적음' 항목이나 '직접 적기'면 금액을 적는다. 넣은 줄은 [빼기]로 무효로 돌린다(까닭 필수).
 * 돈 셈은 서버가 한다 — 금액 상자는 보여 주기만 하는 미리 보기고, 여기서는 칸을 모아 보낼 뿐이다.
 * 두 번 눌러도 한 번만 들어간다: 저장하는 동안 단추를 막고(openDialog), 서버가 같은 값이라며 409 를 주면 화면만 새로 읽는다.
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

  /** 그 사람 그날 이미 넣은 추가 금액(달 화면에서 찾는다). */
  function dayExtras(person, day) {
    var d = (person.days || []).filter(function (x) { return x.day === day; })[0];
    return (d && d.extras) || [];
  }

  /** 줄에서 열었으면 그 줄(주문 · 품목이 맞는 것)에 붙은 추가만, 아니면 그날 것 전부. */
  function lineExtras(list, at) {
    if (!at.order_id) return list;
    return list.filter(function (x) { return x.order_id === at.order_id && (!at.item_ref || !x.item_ref || x.item_ref === at.item_ref); });
  }

  /** 시안 로그 한 줄 — "고급 하드웨어 1건 · 50,000원 — 정산 담당자가 11/27 넣음". */
  function logText(x, cat) {
    var m = (cat.extras || []).filter(function (e) { return e.label === x.label; })[0];
    var md = String(x.created_at || '').slice(5, 10).replace('-', '/');
    return (x.label ? x.label + (x.qty != null ? ' ' + x.qty + ((m && m.unit) || '건') : '') + ' · ' : '') + won(x.amount) + '원'
      + (md ? ' — ' + (x.created_by ? x.created_by + ' ' : '') + md + ' 넣음' : '');
  }

  function optionText(x) {
    if (x.free_amount) return x.label + ' — 금액을 그때 적음';
    return x.label + ' — ' + won(x.unit_price) + '원 / ' + (x.unit || '건') + '당';
  }

  /** [−] 개수 [+] (시안 .stepper). 1 아래로는 내려가지 않는다. 바꾸면 input 이벤트를 내 창 미리 보기가 따라온다. */
  function stepper(input) {
    function step(n) {
      var v = Math.max(1, (P.numValue(input) || 1) + n);
      P.numSet(input, v);
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
    var minus = el('button', 's-ip-step-btn', '−'), plus = el('button', 's-ip-step-btn', '+');
    minus.type = 'button'; plus.type = 'button';
    minus.setAttribute('aria-label', '하나 줄이기'); plus.setAttribute('aria-label', '하나 늘리기');
    minus.addEventListener('click', function () { step(-1); });
    plus.addEventListener('click', function () { step(1); });
    input.classList.add('s-ip-step-in');
    input.setAttribute('aria-label', '개수');
    return add(el('span', 's-ip-stepper'), minus, input, plus);
  }

  /**
   * target(선택) = {order_id, item_ref, item_name} — 내역 표의 줄에서 열면 그 주문 · 품목을 싣는다.
   * day 가 없으면(머리 줄 [추가 금액 넣기]) 날짜 칸을 띄워 고르게 한다 — 줄이 없는 날(ERP 쓰기 전 건)에도 넣는다.
   */
  P.openExtra = async function (ctx, person, day, target) {
    var at = target || {}, cat, pick = !day;
    var span = pick && typeof P.dayRange === 'function' ? P.dayRange(typeof P.closeMonth === 'function' ? P.closeMonth(ctx) : ctx.state.month) : null;
    if (pick) day = span ? span.start : String(ctx.state.month || '') + '-01';
    try {
      cat = await P.loadCatalog(ctx, day);
    } catch (err) {
      cat = { extras: [], as_items: [] };   // 설정을 못 읽어도 '직접 적기'는 된다
    }
    var f = {}, done = pick ? [] : lineExtras(dayExtras(person, day), at);
    function picked() { return f.item.value === 'own' ? null : cat.extras[Number(f.item.value)]; }
    function sync() {
      var x = picked(), fixed = !!x && !x.free_amount;
      f.rows.qty.hidden = !fixed;
      f.rows.amount.hidden = fixed;
      f.unit.textContent = fixed ? (x.unit || '건') : '';
      if (fixed) {
        var q = P.parseNum(f.qty.value), ok = q !== null && !Number.isNaN(q);
        f.calc.textContent = won(x.unit_price) + '원 × ' + (ok ? q : '—') + (x.unit || '건');
        f.total.textContent = ok ? won(Math.round(Number(x.unit_price || 0) * Number(q))) + '원' : '—';
      } else {
        var a = P.parseWon(f.amount.value);
        f.calc.textContent = '직접 넣은 금액';
        f.total.textContent = a === null || Number.isNaN(a) ? '0원' : won(a) + '원';
      }
    }
    P.openDialog(ctx, {
      title: '추가 금액 넣기',
      sub: pick ? ['시공자 ' + person.worker + ' · 내역에 줄이 없는 날에도 넣습니다'] : [{ b: P.shortDay(day) + '(' + P.weekday(day) + ')', t: at.order_id ? [' #' + at.order_id, at.customer_name, at.item_name].filter(Boolean).join(' · ').replace(/^ #/, ' · #') : '' }, '시공자 ' + person.worker],
      okText: '추가 금액 넣기',
      build: function (body) {
        f.item = el('select', 's-ip-in s-ip-in--text');
        cat.extras.forEach(function (x, i) { var o = el('option', '', optionText(x)); o.value = String(i); f.item.appendChild(o); });
        var own = el('option', '', '직접 적기 — 금액을 적음'); own.value = 'own'; f.item.appendChild(own);
        f.item.value = cat.extras.length ? '0' : 'own';
        f.qty = P.input('num', '1', ''); f.amount = P.input('num', '', ''); f.order = P.input('num', at.order_id ? String(at.order_id) : '', '주문 번호', true);   // 주문 번호는 쉼표 없이
        f.memo = P.textarea('', '예) 현장에서 콘센트 2개 더 달았음');
        f.unit = el('span', 's-ip-unit');
        f.rows = {
          qty: add(el('div', 's-ip-fld'), el('div', 's-ip-fld-lb', '개수'), add(el('div', 's-ip-fld-row'), stepper(f.qty), f.unit)),
          amount: add(P.field('금액 직접 넣기', f.amount, '원'), P.fieldHelp('제품에 따라 금액이 달라 직접 넣습니다. 빼는 금액은 넣을 수 없습니다.')),
        };
        f.calc = el('span', 's-ip-amtbox-sub'); f.total = el('span', 's-ip-amtbox-a', '0원');
        var log = add(el('ul', 's-ip-logbox'), el('li', 's-ip-logbox-h', at.order_id ? '이 줄에 이미 넣은 것' : '이 날 이미 넣은 것'));
        if (!done.length) log.appendChild(el('li', '', '아직 없습니다.'));
        done.forEach(function (x) { log.appendChild(el('li', '', logText(x, cat))); });
        log.appendChild(el('li', 's-ip-logbox-gap', '새로 넣으면 넣은 사람과 시각이 함께 남습니다.'));
        f.orderRow = P.field('주문 번호 (선택)', f.order);
        f.orderRow.hidden = !!at.order_id;   // 줄에서 열면 주문이 이미 정해져 있다
        f.date = P.input('date', day, '');
        if (span) { f.date.min = span.min; f.date.max = span.max; }
        if (pick) body.appendChild(P.field('날짜', f.date));
        add(body, P.field('항목', f.item), f.rows.qty,
          add(el('div', 's-ip-amtbox'), el('span', 's-ip-amtbox-l', '금액'), f.calc, f.total),
          f.rows.amount, f.orderRow, P.field('메모', f.memo), pick ? null : log);
      },
      onInput: sync,
      onOk: async function () {
        var x = picked();
        if (pick && !/^\d{4}-\d{2}-\d{2}$/.test(f.date.value)) throw new Error('날짜를 골라 주세요.');
        var payload = { kind: 'EXTRA', work_date: pick ? f.date.value : day, worker_name: person.worker, reason: f.memo.value.trim() || null };
        var oid = P.parseWon(f.order.value);
        if (Number.isNaN(oid)) throw new Error('주문 번호는 숫자로 적어 주세요.');
        if (oid !== null) payload.order_id = oid;
        if (at.item_ref && oid !== null && oid === Number(at.order_id)) payload.item_ref = at.item_ref;   // 주문을 바꾸면 품목은 싣지 않는다
        if (x && !x.free_amount) {
          var qty = P.parseNum(f.qty.value);
          if (qty === null || Number.isNaN(qty)) throw new Error('개수를 숫자로 적어 주세요.');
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

  /** 기사님 내역 머리 줄의 [추가 금액 넣기] — [가불 적기] 바로 뒤. 내역에 줄이 없는 날 · 주문도 날짜 · 주문 번호를 적어 넣는다. */
  P.extraHead = function (ctx, p, panel) {
    var push = panel.querySelector('.s-ipp-ph3 .s-ipp-push');
    if (!push) return;
    [].slice.call(push.querySelectorAll('.s-ipx-open')).forEach(function (n) { n.remove(); });
    var b = el('button', 's-ipp-btn s-ipx-open'), i = el('i', 'fas fa-plus');
    i.setAttribute('aria-hidden', 'true');
    b.type = 'button';
    add(b, i, ' 추가 금액 넣기');
    if (P.canWrite(ctx)) b.addEventListener('click', function () { P.openExtra(ctx, p, null); });
    else { b.disabled = true; b.title = '마감한 달은 넣을 수 없습니다.'; }
    var adv = push.querySelector('.s-ipa-open');
    push.insertBefore(b, adv ? adv.nextSibling : push.firstChild);
  };

  P.extra = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
