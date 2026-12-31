/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ 확인 필요 화면(시안 render3 · chkRow, 설계서 §5.1.7 · §5.1.9 · §5.6.2 2-C).
 *
 * 숫자 칸 "확인 필요"를 누르면 P.showIssues 로 몸통이 이 화면으로 바뀌고, [돌아가기]로 P.hideIssues 한다.
 * 서버가 준 '셈에서 빠진 것'을 종류별로 한 줄 카드(종류 | 무엇 · 왜 | 그 자리에서 고치기)로 그린다.
 * 오른쪽 고치기 칸은 installer-pay-issues-fix.js(P.ipFixCell). 돈 셈 · 판정은 서버가 한다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var LEFT_OUT = { LINE: '이 줄이 빠졌습니다', ITEM: '이 품목이 빠졌습니다', FILL: '5자 채움이 빠졌습니다', FREIGHT: '운임이 빠졌습니다',
    OVERRIDE: '고친 금액이 빠졌습니다', MEASURE: '실측비가 빠졌습니다', PAY: '지급액에서 빠졌습니다' };
  /** 종류 알약 색(시안 KIND_LABEL · 상태 배지에 무채색 금지). */
  var TONE = { NO_CATEGORY: 'warn', NO_DISTANCE: 'teal', NO_WORKER: 'bad', UNKNOWN_NAME: 'vio', ZERO_UNITS: 'org', AS_CHECK: 'asv',
    ORPHAN_OVERRIDE: 'edit', NO_TAX_TYPE: 'vio', NO_RATE: 'warn', NOT_INSTALL: 'org', NAME_SPLIT_FAILED: 'vio', AS_NAME_ON_MAIN: 'vio',
    WORKERS_CHANGED: 'bad', AS_PAY_DECIDE: 'vio', NO_DATE: 'bad', NO_ITEMS: 'bad', FILL_HELD: 'warn', FREIGHT_HELD: 'warn', NO_BRANCH_ORIGIN: 'teal', NO_BRANCH_DISTANCE: 'teal', BRANCH_MOVED: 'org', OTHER: 'info' };
  /** 카드 가운데 '왜' 줄(시안 CHECKS.why). 없는 종류는 서버의 how 글을 쓴다. */
  var WHY = {
    NO_CATEGORY: '이름에 맞는 분류 규칙이 없어 1자 단가를 정하지 못했습니다.',
    NO_DISTANCE: '주소를 찾지 못해 거리를 재지 못했습니다. 운임을 정할 수 없습니다.',
    NO_WORKER: '시공자가 비어 있어 누구 몫인지 알 수 없습니다.',
    UNKNOWN_NAME: function (it) { return '시공자 이름 "' + (it.worker || '') + '"이 출고 설정에 없습니다. 이름이 바뀌었거나 그만두신 분일 수 있습니다.'; },
    ZERO_UNITS: '자수가 0으로 들어와 있어 시공비가 0원이 됩니다.',
    AS_PAY_DECIDE: '월급 받는 AS 기사님이 다녀온 유상 AS 입니다. 시공비를 따로 드릴지 회계 담당자가 정해 주세요.',
    AS_CHECK: 'AS 방문 금액이나 실제로 간 기사님이 정해지지 않았습니다. 항목을 고르거나 금액을 넣어 주세요. 이 방문 장소도 그날 가장 먼 곳 운임 계산에 들어갑니다(운임은 하루 한 번).',
    NO_BRANCH_ORIGIN: '거점 주소가 비었거나 위치를 찾지 못해 실측비를 계산하지 못했습니다.',
    NO_BRANCH_DISTANCE: '거점에서 이 집까지 거리를 재지 못했습니다. 실측비를 정할 수 없습니다.',
    BRANCH_MOVED: '실측비를 고친 뒤에 주문의 실측일이나 담당자가 바뀌었습니다. 고친 금액은 합계에서 뺐습니다.',
  };

  /** AS 줄 확인 창. o = { day, order_id, slot, entryId }. 실제 간 기사님과 AS 항목(또는 금액)을 적거나 '안 갔음'으로 확정한다. */
  P.openAsConfirm = async function (ctx, o) {
    var cat = { as_items: [] }, f = {};
    try { cat = await P.loadCatalog(ctx, o.day); } catch (err) { /* 설정을 못 읽어도 금액 직접 적기는 된다 */ }
    function base(extra) {
      var name = f.who.value.trim();
      if (!name) throw new Error('실제로 간 기사님 이름을 적어 주세요.');
      var p = Object.assign({ kind: 'AS_VISIT', work_date: o.day, order_id: o.order_id, worker_name: name, slot_worker: o.slot || '' }, extra);
      if (o.entryId) p.replaces = o.entryId;
      return p;
    }
    P.openDialog(ctx, {
      title: 'AS 줄 확인', sub: P.shortDay(o.day) + ' · 주문 #' + o.order_id + (o.slot ? ' · 원래 ' + o.slot : ''),
      okText: '확인 저장', altText: '안 갔음',
      build: function (body) {
        f.who = P.input('text', o.who || o.slot || '', '기사님 이름');
        f.who.setAttribute('list', 'foms-settle-ip-names');
        var dl = el('datalist'); dl.id = 'foms-settle-ip-names';
        (ctx.state.names || []).forEach(function (n) { var op = el('option'); op.value = n; dl.appendChild(op); });
        f.item = el('select', 's-ip-in s-ip-in--text');
        cat.as_items.forEach(function (x, i) { var op = el('option', '', x.label + ' (' + P.won(x.amount) + '원)'); op.value = String(i); f.item.appendChild(op); });
        var own = el('option', '', '금액만 직접 적기'); own.value = 'own'; f.item.appendChild(own);
        f.item.value = cat.as_items.length ? '0' : 'own';
        f.amount = P.input('num', '', ''); f.amountRow = P.field('금액', f.amount, '원');
        function sync() { f.amountRow.hidden = f.item.value !== 'own'; }
        f.item.addEventListener('change', sync);
        add(body, P.field('실제로 간 기사님', f.who), dl, P.field('AS 항목', f.item), f.amountRow,
          el('p', 's-ip-hint', '가지 않았다면 [안 갔음]을 누르세요. 금액 0원으로 확정되고 운임도 붙지 않습니다.'));
        sync();
      },
      onOk: async function () {
        var x = f.item.value === 'own' ? null : cat.as_items[Number(f.item.value)], p;
        if (x) p = base({ as_item_key: x.key });
        else {
          var a = P.parseWon(f.amount.value);
          if (a === null || Number.isNaN(a)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
          p = base({ amount: a });
        }
        await P.request('POST', ctx.urls.entries, p);
      },
      onAlt: async function () { await P.request('POST', ctx.urls.entries, base({ absent: true, amount: 0 })); },
    });
  };

  /* ── 카드 ── */
  function keyOf(k, it) { return [k.code, k.reason, it.day, it.worker, it.order_id, it.item_ref, it.entry_id].join('|'); }
  function dayLabel(day) { return day ? P.shortDay(day) + '(' + P.weekday(day) + ')' : '이 달 전체'; }

  /** 카드 가운데 '왜' 줄. 종류별 글이 없으면 서버의 how 글을 쓴다(그때는 오른쪽 칸에 같은 글을 또 쓰지 않는다 — P.ipFixCell). */
  function whyOf(k, it) { return typeof WHY[k.code] === 'function' ? WHY[k.code](it) : (WHY[k.code] || k.how || LEFT_OUT[k.left_out] || ''); }
  P.ipWhy = whyOf;
  /** 머리 줄의 고객 · 주소. 확인 필요 칸에 있으면 그것, 없으면 달 화면의 그 주문 줄(같은 날 → 다른 날) — 고객 · 주소는 주문 것이다. */
  function place(ctx, it) {
    var f = P.ipFindLine ? P.ipFindLine(ctx, it) : null, l = f ? f.line : {};
    if (!l.customer_name && !l.address && it.order_id) {
      ((ctx.state.data || {}).people || []).forEach(function (p) { (p.days || []).forEach(function (d) {
        (d.lines || []).concat(d.as_lines || []).forEach(function (x) { if (!l.customer_name && !l.address && x.order_id === it.order_id) l = x; });
      }); });
    }
    return [it.customer_name || l.customer_name, it.address || l.address].filter(Boolean);
  }

  /** 카드 가운데 줄 — 주문 번호는 ERP 주문 화면으로 가는 링크, 나머지(장소 · 시공자)는 글자. */
  function infoSpan(ctx, it) {
    var rest = [].concat(place(ctx, it), it.worker && it.item_name ? '시공자 ' + it.worker : '').filter(Boolean);
    if (!it.order_id && !rest.length) return null;
    var sp = el('span', '', ' · ');
    if (it.order_id) add(sp, P.orderLink(it.order_id, '', it.order_no || '주문 #' + it.order_id), rest.length ? ' · ' : null);
    return add(sp, rest.join(' · '));
  }

  /** 카드 = 종류 · 날짜 | 품목 · 주문 · 고객 · 주소 · 시공자 + 왜 | 고치기(시안 chkRow). */
  function card(ctx, k, it, mark) {
    var c = el('div', 's-ipi-card' + (mark && !mark.keep ? ' is-fixed' : ''));
    if (it.worker) c.dataset.worker = it.worker;
    if (it.order_id) { c.dataset.order = it.order_id; c.dataset.item = it.item_ref || ''; c.dataset.code = k.code; }   // 내역 창 [자수 넣기]가 이 카드로 온다
    var tip = [LEFT_OUT[k.left_out], k.how].filter(Boolean).join(' · ');
    add(c, add(el('div', 's-ipi-kind'), P.chip(k.reason, TONE[k.code] || 'info', tip), el('div', 's-ipi-day', dayLabel(it.day))));
    add(c, add(el('div', 's-ipi-what'), el('b', '', it.item_name || it.worker || '하루 전체'), infoSpan(ctx, it), el('div', 's-ipi-why', whyOf(k, it))));
    var side = el('div', 's-ipi-side');
    if (mark && !mark.keep) side.appendChild(P.chip(mark.msg, 'ok'));
    else {
      if (P.canWrite(ctx, it.day || null) && P.ipFixCell) P.ipFixCell(ctx, k, it, side, function (msg, keep, dialogReloads) { fixed(ctx, k, it, msg, keep, dialogReloads); });
      if (mark) side.appendChild(P.chip(mark.msg, 'ok'));
    }
    c.appendChild(side);
    return c;
  }

  /** 고친 카드를 기억해 두고(다시 읽어도 초록으로 남게) 바로 다시 그린다. 서버에서 빠지는 고침이면 달 화면을 다시 읽는다. */
  function fixed(ctx, k, it, msg, keep, dialogReloads) {
    var st = ctx.state;
    (st.ipDone = st.ipDone || {})[keyOf(k, it)] = { msg: msg, keep: !!keep, kind: k, it: it };
    if (st.ipLast) render(ctx, st.ipLast);
    if (!keep && !dialogReloads) ctx.reload();
  }

  /** 한 종류가 길면 앞 FOLD 장만 보이고 나머지는 [나머지 N건 더 보기]로 펼친다. */
  var FOLD = 5;
  function moreButton(rest) {
    var more = '나머지 ' + rest.length + '건 더 보기';
    var b = el('button', 's-ops-btn s-ipi-btn s-ipi-more', more);
    b.type = 'button';
    b.setAttribute('aria-expanded', 'false');
    b.addEventListener('click', function () {
      var open = b.getAttribute('aria-expanded') !== 'true';
      rest.forEach(function (r) { r.hidden = !open; });
      b.setAttribute('aria-expanded', String(open));
      b.textContent = open ? '접기' : more;
    });
    return b;
  }

  function head(ctx, n) {
    var back = el('button', 's-ops-btn s-ipi-btn', '← 설치 시공비 탭으로 돌아가기');
    back.type = 'button';
    back.addEventListener('click', function () { P.hideIssues(ctx); });
    return add(el('div', 's-ipi-head'), el('h3', '', '확인 필요 ' + n + '건'), back);
  }
  function lead(text) { return el('p', 's-ipi-lead', text); }

  function render(ctx, data) {
    var box = ctx.els.issues, st = ctx.state, done = st.ipDone || {}, seen = {}, left = 0, list = el('div', 's-ipi-list');
    st.ipLast = data;
    (data.kinds || []).forEach(function (k) {
      var green = [], live = [];
      (k.items || []).forEach(function (it) {
        var m = done[keyOf(k, it)]; seen[keyOf(k, it)] = 1;
        if (m && !m.keep) green.push(card(ctx, k, it, m)); else { live.push(card(ctx, k, it, m)); left += 1; }
      });
      Object.keys(done).forEach(function (key) { var m = done[key]; if (!seen[key] && !m.keep && m.kind.code === k.code && m.kind.reason === k.reason) green.push(card(ctx, k, m.it, m)); });
      left += Math.max(0, (k.count || 0) - (k.items || []).length);
      live.forEach(function (c, i) { c.hidden = i >= FOLD; });
      green.concat(live).forEach(function (c) { list.appendChild(c); });
      if (live.length > FOLD) list.appendChild(moreButton(live.slice(FOLD)));
    });
    box.textContent = '';
    add(box, head(ctx, left), lead('아래 줄은 고치기 전까지 합계에 넣지 않습니다. 고치면 바로 계산에 들어갑니다.'));
    if (!list.childNodes.length) box.appendChild(lead('확인할 것이 없습니다. 모두 고쳤습니다.'));
    box.appendChild(list);
    focus(ctx);
  }

  /** 이름 옆 '확인 n건'에서 들어오면 그 사람 첫 카드로 데려간다(한 번만). */
  function focus(ctx) {
    var who = ctx.state.ipFocus, one = ctx.state.ipFocusItem, box = ctx.els.issues, hit = null;
    if (!who && !one) return;
    if (one) box.querySelectorAll('.s-ipi-card[data-order]').forEach(function (c) {   // 자수 0 품목 카드 하나(품목 번호까지 맞는 것)
      if (!hit && c.dataset.code === 'ZERO_UNITS' && c.dataset.order === String(one.order_id) && c.dataset.item === String(one.item_ref || '')) hit = c;
    });
    else box.querySelectorAll('.s-ipi-card[data-worker]').forEach(function (c) { if (!hit && c.dataset.worker === who) hit = c; });
    ctx.state.ipFocus = ctx.state.ipFocusItem = null;
    if (!hit) return;
    for (var b = hit; hit.hidden && b; b = b.nextElementSibling) if (b.classList.contains('s-ipi-more')) { b.click(); break; }
    hit.classList.add('is-focus');
    hit.scrollIntoView({ block: 'center' });
  }

  function view(ctx, open) {
    var box = ctx.els.issues;
    ctx.root.classList.toggle('is-ip-issues', open);
    box.classList.add('s-ipi-page');
    box.hidden = !open;
    if (typeof P.onIssuesView === 'function') P.onIssuesView(ctx, open);
  }
  /** 확인 필요 화면 열기. opt.worker 가 있으면 그 사람 카드로, opt.order_id · item_ref 가 있으면 그 자수 0 품목 카드로 내려간다. */
  P.showIssues = function (ctx, opt) {
    if (!ctx.els.issues) return;
    ctx.state.ipOpen = true;
    ctx.state.ipFocus = (opt && opt.worker) || null;
    ctx.state.ipFocusItem = opt && opt.order_id ? { order_id: opt.order_id, item_ref: opt.item_ref } : null;
    view(ctx, true);
    return P.loadIssues(ctx);
  };
  P.hideIssues = function (ctx) {
    if (!ctx.els.issues) return;
    ctx.state.ipOpen = false; ctx.state.ipDone = {}; ctx.state.ipLast = null;
    view(ctx, false);
    ctx.els.issues.textContent = '';
  };

  /** 달 화면을 다시 읽을 때마다 부른다. 화면이 닫혀 있으면 아무것도 읽지 않는다. */
  P.loadIssues = async function (ctx) {
    var box = ctx.els.issues, st = ctx.state, seq = (st.issueSeq = (st.issueSeq || 0) + 1);
    if (!box) return;
    if (st.ipMonth !== st.month) { st.ipDone = {}; st.ipLast = null; st.ipMonth = st.month; }
    if (!st.ipOpen) { box.hidden = true; return; }
    box.hidden = false;
    if (!P.canWrite(ctx, null) || !ctx.urls.issues) {
      box.textContent = '';
      add(box, head(ctx, 0), lead(st.data && st.data.closed ? '마감한 달이라 여기서는 고칠 수 없습니다. 고치려면 먼저 마감을 풀어 주세요.' : '달 자료를 읽은 뒤에 볼 수 있습니다.'));
      return;
    }
    try {
      var got = await Promise.all([P.request('GET', ctx.urls.issues + '?month=' + encodeURIComponent(st.month)),
        P.ipSettings ? P.ipSettings(ctx, true).catch(function () { return null; }) : null]);
      if (seq === st.issueSeq && st.ipOpen) render(ctx, got[0].data || {});
    } catch (err) {
      if (seq !== st.issueSeq) return;
      box.textContent = '';
      add(box, head(ctx, 0), lead('확인 필요 목록을 읽지 못했습니다. ' + err.message));
    }
  };

  P.issues = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
