/**
 * 정산 대시보드 · 탭 "설치 시공비" — 화면 상태를 주소(쿼리)에 담는다.
 *
 * F5 로 새로 읽거나, 주문 화면에 갔다가 저장하고 돌아와도 같은 화면(기간 · 시공자 · 검색 · 열린 내역 창)이 다시 뜨게 한다.
 * 주소 이름표(기본값과 같은 값은 주소에 남기지 않는다):
 *   ip_mode(year|day) · ip_month(YYYY-MM) · ip_day(YYYY-MM-DD) · ip_year(YYYY) · ip_w(시공자 이름, 여러 번) ·
 *   ip_q(이름 찾기) · ip_view(unchecked) · ip_status(done|notdone) · ip_open(열린 내역 창 기사님 열쇠) · ip_ask(알림에서 온 기사님 문의 번호 — ip_open 과 같이 올 때만)
 * - 마운트 때 P.urlRead 가 주소를 읽어 상태를 채운다(이상한 값은 조용히 버리고 기본값으로).
 * - 상태가 바뀔 때마다 P.urlSync 가 history.replaceState 로 주소를 맞춘다(타자 칠 때마다 쓰지 않게 잠깐 모아서).
 * - 답을 기다리는 기사님 문의를 표 위 띠와 이름 옆 알약에 보이고(P.drawWaiting), 누르면 그 달 · 그 시공비 줄로 간다(P.goInquiry).
 * - 열린 내역 창은 첫 조회가 끝난 뒤 P.urlAfterLoad 가 연다. 다른 쿼리(tab 등)는 건드리지 않는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var KEYS = ['mode', 'month', 'day', 'year', 'w', 'q', 'view', 'status', 'open', 'ask'];
  var DELAY_MS = 250;

  function one(params, name) { return params.get('ip_' + name) || ''; }

  /** 주소 → 상태. 이상한 값은 건드리지 않는다(기본값이 남는다). */
  P.urlRead = function (ctx) {
    var st = ctx.state, params = new URLSearchParams(window.location.search);
    var mode = one(params, 'mode'), month = one(params, 'month'), day = one(params, 'day'), year = one(params, 'year');
    ctx.urlPath = window.location.pathname;
    if (P.monthOk(month)) { st.month = month; st.year = month.slice(0, 4); }
    if (/^\d{4}$/.test(year) && +year >= 2000 && +year <= 2100) st.year = year;
    if (mode === 'year') st.mode = 'year';
    if (mode === 'day' && /^\d{4}-\d{2}-\d{2}$/.test(day) && day.slice(0, 7) === st.month) { st.mode = 'day'; st.day = day; }
    if (['done', 'notdone'].indexOf(one(params, 'status')) >= 0) st.status = one(params, 'status');
    if (one(params, 'view') === 'unchecked') st.view = 'unchecked';
    var q = one(params, 'q').slice(0, 60);
    if (q) { st.query = q; if (ctx.els.query) ctx.els.query.value = q; }
    var who = params.getAll('ip_w').filter(Boolean);
    if (who.length) { st.picked = who; st.urlPicked = true; }
    if (st.mode !== 'year' && one(params, 'open')) st.pendingOpen = one(params, 'open');
    st.askId = st.pendingOpen && /^\d{1,9}$/.test(one(params, 'ask')) ? Number(one(params, 'ask')) : null;
  };

  function put(params, name, value) { if (value) params.set('ip_' + name, value); }

  /** 상태 → 주소(바로). */
  P.urlWrite = function (ctx) {
    if (!ctx.root.isConnected || window.location.pathname !== ctx.urlPath) return;   // 다른 화면으로 옮겨 갔으면 쓰지 않는다
    var st = ctx.state, params = new URLSearchParams(window.location.search), year = st.mode === 'year';
    KEYS.forEach(function (k) { params.delete('ip_' + k); });
    params.delete('ip_w');
    put(params, 'mode', st.mode === 'month' ? '' : st.mode);
    put(params, 'month', year || (st.mode === 'month' && st.month === P.defaultMonth()) ? '' : st.month);
    put(params, 'day', st.mode === 'day' ? st.day : '');
    put(params, 'year', year ? String(st.year) : '');
    (st.picked || []).forEach(function (n) { params.append('ip_w', n); });
    put(params, 'q', st.query);
    put(params, 'view', st.view === 'all' ? '' : st.view);
    put(params, 'status', st.status === 'all' ? '' : st.status);
    put(params, 'open', year ? '' : (st.panelKey || st.pendingOpen || ''));
    put(params, 'ask', !year && (st.panelKey || st.pendingOpen) && st.askId ? String(st.askId) : '');
    var qs = params.toString(), next = window.location.pathname + (qs ? '?' + qs : '') + window.location.hash;
    if (next !== window.location.pathname + window.location.search + window.location.hash) window.history.replaceState(window.history.state, '', next);
  };

  /** 상태가 바뀔 때마다 부른다 — 잠깐 모아서 한 번만 쓴다. */
  P.urlSync = function (ctx) {
    window.clearTimeout(ctx.urlTimer);
    ctx.urlTimer = window.setTimeout(function () { P.urlWrite(ctx); }, DELAY_MS);
  };

  /** 첫 조회가 끝난 뒤 — 없는 기사님이면 거르기를 풀고, 주소에 있던 내역 창을 연다. */
  P.urlAfterLoad = function (ctx) {
    var st = ctx.state, key = st.pendingOpen;
    st.pendingOpen = null;
    if (st.urlPicked) {
      st.urlPicked = false;
      if (st.picked && !st.picked.length) { st.picked = null; P.syncFilters(ctx); P.redraw(ctx); }
    }
    if (key && st.mode !== 'year') P.openPanel(ctx, key);   // 없는 기사님이면 renderPanel 이 조용히 닫는다
    P.urlSync(ctx);
  };

  /* ═══════════════ 답을 기다리는 문의 — 띠 · 알약 · 바로 가기 ═══════════════ */

  /** 문의의 달로 옮겨 그 기사님 창을 열고 그 줄로 내려간다. 지금 보는 달에 있으면 다시 읽지 않는다. */
  P.goInquiry = function (ctx, q) {
    var st = ctx.state;
    st.askId = q.id; ctx.inqSeen = false; ctx.inqGo = true;
    if (st.ipOpen && P.hideIssues) P.hideIssues(ctx);
    var here = st.shown && st.mode === 'month' && st.month === q.month && st.status === 'all';
    if (here && P.findPerson(ctx, q.worker_key)) { P.openPanel(ctx, q.worker_key); return Promise.resolve(); }
    P.closePanel(ctx);
    Object.assign(st, { mode: 'month', day: '', status: 'all', pendingOpen: q.worker_key });
    var turn = ctx.inqTurn = (ctx.inqTurn || 0) + 1;   // 연달아 누르면 마지막 것만 연다
    return P.setMonth(ctx, q.month).then(function () {
      if (turn === ctx.inqTurn) st.pendingOpen = null;
    });
  };

  /** '12/09 · 자수가 다릅니다'. 날을 고르지 않은 문의는 '12월 전체'. */
  function askText(q) {
    var day = (q.line_ref || {}).day;
    return [day ? P.shortDay(day) : Number(q.month.slice(5, 7)) + '월 전체', q.reason_label].filter(Boolean).join(' · ');
  }

  function askButton(ctx, q, cls, text) {
    var b = P.el('button', cls, text);
    b.type = 'button';
    b.title = q.message || '';
    b.addEventListener('click', function () { P.goInquiry(ctx, q); });
    return b;
  }

  /** 이름 옆 '문의 n건' — 보고 있는 달의 것만. 표를 다시 그릴 때마다 부른다. */
  P.markWaiting = function (ctx) {
    var st = ctx.state;
    ctx.els.rows.querySelectorAll('.s-ipw-pill').forEach(function (n) { n.remove(); });
    if (st.mode === 'year') return;
    ctx.els.rows.querySelectorAll('tr[data-settlement-ip-row]').forEach(function (tr) {
      var asked = (ctx.inqWaiting || []).filter(function (q) { return q.month === st.month && q.worker_key === tr.getAttribute('data-settlement-ip-row'); });
      if (asked.length) tr.querySelector('.s-ip-name').appendChild(askButton(ctx, asked[0], 's-ip-chip s-ip-chip--rose s-ip-issuechip s-ipw-pill', '문의 ' + asked.length + '건'));
    });
  };

  /** 표 위 띠 — 어느 달을 보든, 누구를 고르든 답을 기다리는 문의를 모두 보인다. */
  P.drawWaiting = function (ctx) {
    var list = ctx.inqWaiting || [], old = ctx.root.querySelector('.s-ipw');
    if (old) old.remove();
    P.markWaiting(ctx);
    P.askWithoutPanel(ctx);
    if (!list.length) return;
    var box = P.el('section', 's-ipw'), row = P.el('div', 's-ipw-list');
    box.setAttribute('aria-label', '답을 기다리는 기사님 문의');
    list.forEach(function (q) { row.appendChild(P.add(askButton(ctx, q, 's-ipw-go'), P.el('b', '', q.worker_name), ' ' + askText(q))); });
    P.add(box, P.el('strong', 's-ipw-title', '답을 기다리는 문의 ' + list.length + '건'), row);
    ctx.els.msg.parentNode.insertBefore(box, ctx.els.msg.nextSibling);
  };

  /**
   * 고른 문의의 기사님이 그 달 표에 없으면(빠진 날을 물었거나 설정에서 이름을 바꿈) 열 창이 없다. 표 위에 답 적는 상자를 바로 보인다.
   * 표나 문의를 받을 때마다 부른다. 같은 문의면 적던 글을 지키려고 그대로 둔다.
   */
  P.askWithoutPanel = function (ctx) {
    var st = ctx.state, old = ctx.root.querySelector('.s-ipw-alone');
    var q = (ctx.inqWaiting || []).filter(function (x) { return x.id === st.askId; })[0];
    var alone = q && st.data && st.mode === 'month' && st.status === 'all' && st.month === q.month && !P.findPerson(ctx, q.worker_key);
    if (alone && old && old.getAttribute('data-alone') === String(q.id)) return;
    if (old) old.remove();
    if (!alone) return;
    ctx.inqDraft = ctx.inqDraft || {};
    var box = P.add(P.el('section', 's-ipw-alone'), P.el('p', 's-ipw-why', q.worker_name + ' 기사님은 ' + Number(q.month.slice(5, 7)) + '월 시공 내역이 없어 여기에서 답합니다.'),
      P.inquiryBox(ctx, { worker: q.worker_name, worker_key: q.worker_key }, q));
    box.setAttribute('data-alone', String(q.id));
    ctx.els.msg.parentNode.insertBefore(box, ctx.els.msg.nextSibling);
    if (ctx.inqSeen) return;
    ctx.inqSeen = true;
    box.scrollIntoView({ block: 'center' });
  };

  P.url = true;
})();
