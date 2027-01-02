/**
 * 정산 대시보드 · 탭 "설치 시공비" — 진입점(마운트 · 조회 · 다시 그리기) (설계서 §5.4, 시안 settlement-installer-pay.html).
 *
 * 한 사람이 한 줄이다. 줄을 누르면 오른쪽에 내역 창이 열린다. 거르기 줄은 installer-pay-filters.js,
 * 숫자 칸은 installer-pay-kpis.js, 표 줄은 installer-pay-rows.js 가 그린다. 이 파일은 맨 마지막에 싣는다.
 * - 첫 조회는 **탭이 열릴 때**다. 루트 속성 `data-settlement-active-tab` 을 관찰한다(commission.js 와 같은 방식).
 * - 월 · 일 보기는 GET /month, 연 보기는 GET /year(사람별 열두 달 합계만 — 확인 끝 · 마감 · 돈 드림은 숨김, 사장님 답 1).
 * - 숫자는 전부 서버가 준 것이다. 리스너는 이 탭 루트 안 위임이고, 전역 리스너는 스왑 재마운트용 3개를 싱글톤 뒤에서 한 번만 단다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};

  var ROOT_SELECTOR = '[data-foms-settlement-installer-pay]';
  var TAB_KEY = 'installer-pay';
  var OPTIONAL = ['settingsExtra', 'footbar', 'dayClose', 'statementImg'];   // 있으면 기다리고, 늦으면 없이 뜬다
  var GRACE_MS = 2500;
  var mounts = P.mounts = P.mounts || [];

  function needed() {
    return !!(P.core && P.rules && P.settings && P.extra && P.override && P.issues && P.detail && P.close && P.adjust &&
      P.charts && P.detailCells && P.issuesFix && P.filters && P.kpis && P.rows);
  }
  function optionalReady() { return OPTIONAL.every(function (k) { return !!P[k]; }); }

  function collectEls(root) {
    var q = function (name) { return root.querySelector('[data-settlement-ip-' + name + ']'); };
    var els = {
      msg: q('msg'), loading: q('loading'), empty: q('empty'), content: q('content'), kpis: q('kpis'),
      grid: q('grid'), rows: q('rows'), foot: q('foot'), panel: q('panel'), issues: q('issues'),
    };
    return Object.assign(els, P.ipFilterHooks({ root: root }));
  }

  function showState(ctx, kind, text) {
    P.hide(ctx.els.loading, kind !== 'loading');
    P.hide(ctx.els.empty, kind !== 'empty');
    P.hide(ctx.els.content, kind !== 'table');
    if (kind === 'empty') ctx.els.empty.textContent = text || '';
  }

  /** 다른 조각이 읽는 거르기 상태(약속 모양). workers 가 빈 배열이면 '모두'. */
  P.filterState = function (ctx) {
    var st = ctx.state;
    return {
      mode: st.mode, year: String(st.year), month: st.month, day: st.mode === 'day' ? st.day : '',
      workers: st.picked ? st.picked.slice() : [], status: st.status, query: st.query, view: st.view,
    };
  };

  /* ═══════════════ 그리기 ═══════════════ */

  function sayMsg(ctx) {
    var st = ctx.state, d = st.data || {}, parts = [];
    if (st.mode !== 'year') {
      if (d.closed) parts.push('마감한 달입니다. 마감 때 굳힌 금액을 보여 드립니다.');
    }
    ctx.els.msg.textContent = parts.join(' ');
    ctx.els.msg.hidden = !parts.length;
  }

  /** 표만 다시(이름 찾기 · 보기). */
  P.redrawList = function (ctx) {
    if (P.urlSync) P.urlSync(ctx);   // 이름 찾기 · 보기가 바뀌면 주소도 맞춘다
    if (!ctx.state.shown) return;
    if (ctx.state.mode === 'year') P.renderYearRows(ctx); else P.renderRows(ctx);
    if (P.markWaiting) P.markWaiting(ctx);   // 이름 옆 '문의 n건'
  };

  /** 숫자 칸 · 표 · 마감 띠 · 그래프 · 내역 창까지 다시(시공자 고르기 · 조회 뒤). */
  P.redraw = function (ctx) {
    var st = ctx.state, year = st.mode === 'year';
    if (P.urlSync) P.urlSync(ctx);   // 시공자 고르기가 바뀌면 주소도 맞춘다
    if (!st.shown) return;
    ctx.root.classList.toggle('is-ip-year', year);
    ctx.root.querySelectorAll('[data-settlement-ip-view], [data-settlement-ip-act="excel"]').forEach(function (b) {
      var box = b.closest('.s-ip-seg') || b;
      box.hidden = year;
    });
    sayMsg(ctx);
    P.renderKpis(ctx);
    P.redrawList(ctx);
    if (P.renderClose) P.renderClose(ctx);   // 연 보기면 확인 끝 · 마감 띠를 숨기고 그래프를 그린다
    if (!year && st.panelKey) P.renderPanel(ctx);
  };

  /* ═══════════════ 조회 ═══════════════ */

  function prunePicked(st) {
    if (!st.picked) return;
    st.picked = st.picked.filter(function (n) { return st.names.indexOf(n) >= 0; });
    if (st.picked.length === st.names.length) st.picked = null;
  }

  function learnMonth(st) {
    var people = st.data.people || [];
    if (!(st.mode === 'month' && st.status === 'all') && st.names.length) return;
    st.names = people.map(function (p) { return p.worker; });
    var days = {};
    people.forEach(function (p) { (p.days || []).forEach(function (d) { days[d.day] = true; }); });
    st.workDays = Object.keys(days).sort();
  }

  async function loadYear(ctx, seq) {
    var st = ctx.state, url = ctx.urls.year + '?' + new URLSearchParams({ year: String(st.year) }).toString();
    var body = await P.request('GET', url);
    if (seq !== st.seq) return;
    ctx.year = { year: String(st.year), data: body.data || {} };
    st.names = (ctx.year.data.people || []).map(function (p) { return p.name; });
    prunePicked(st);
    st.shown = true;
    showState(ctx, 'table');
    P.syncFilters(ctx);
    P.redraw(ctx);
    if (P.urlAfterLoad) P.urlAfterLoad(ctx);
  }

  async function loadMonth(ctx, seq) {
    var st = ctx.state, q = new URLSearchParams({ month: st.month });
    if (st.mode === 'day' && st.day) q.set('day', st.day);
    if (st.status !== 'all') q.set('status', st.status);
    var body = await P.request('GET', ctx.urls.month + '?' + q.toString());
    if (seq !== st.seq) return;
    st.data = body.data || {};
    learnMonth(st);
    prunePicked(st);
    P.syncFilters(ctx);
    if (!(st.data.people || []).length && st.mode === 'month' && st.status === 'all') {
      st.shown = false;
      showState(ctx, 'empty', st.data.settings_version === 0
        ? '시공비 설정을 아직 저장하지 않았습니다. 오른쪽 위 [설정]에서 단가와 기사님을 먼저 넣어 주세요.'
        : '이 달에는 시공 내역이 없습니다.');
      P.closePanel(ctx);
      return;
    }
    st.shown = true;
    showState(ctx, 'table');
    P.redraw(ctx);
    P.loadIssues(ctx);
    if (P.urlAfterLoad) P.urlAfterLoad(ctx);
  }

  /** 늦게 온 옛 응답은 버린다(seq). */
  async function load(ctx) {
    var st = ctx.state, seq = ++st.seq;
    if (P.urlSync) P.urlSync(ctx);   // 기간 · 시공 끝 거르기가 바뀌어 다시 읽을 때 주소도 맞춘다
    if (st.mode !== 'year' && !P.monthOk(st.month)) return;
    if (!st.shown) showState(ctx, 'loading');
    if (P.followInquiries) P.followInquiries(ctx);   // 답을 기다리는 문의 띠(installer-pay-inquiry.js)
    try {
      if (st.mode === 'year') await loadYear(ctx, seq); else await loadMonth(ctx, seq);
      if (P.askWithoutPanel) P.askWithoutPanel(ctx);
    } catch (err) {
      if (seq !== st.seq) return;
      st.data = null; st.shown = false; st.loaded = false;   // 다음에 탭을 열 때 다시 시도한다
      P.closePanel(ctx);
      showState(ctx, 'empty', err.message);
    }
  }
  P.reload = function (ctx) { return load(ctx); };

  function ensureLoaded(ctx) {
    if (ctx.state.loaded) return;
    ctx.state.loaded = true;
    load(ctx);
  }

  /** 표 줄 · 숫자 칸 누르기(시안 1052~1055). 맨 앞 확인 끝 칸 안에서는 내역 창을 열지 않는다. */
  function bind(ctx) {
    var st = ctx.state;
    ctx.root.addEventListener('click', function (e) {
      var who = e.target.closest('[data-settlement-ip-issues-for]');
      if (who) { P.showIssues(ctx, { worker: who.getAttribute('data-settlement-ip-issues-for') }); return; }
      if (e.target.closest('[data-settlement-ip-checks]')) { if (st.mode !== 'year') P.showIssues(ctx); return; }
      if (st.mode === 'year' || !ctx.els.rows.contains(e.target)) return;
      if (e.target.closest('td.s-ip-ckcell')) return;
      var open = e.target.closest('[data-settlement-ip-open]');
      if (open) { P.openPanel(ctx, open.getAttribute('data-settlement-ip-open')); return; }
      var row = e.target.closest('tr[data-settlement-ip-row]');
      if (row && !e.target.closest('button, a, input, label, select')) P.openPanel(ctx, row.getAttribute('data-settlement-ip-row'));
    });
    P.bindFilters(ctx);
    P.bindDetail(ctx);
    if (P.bindSettings) P.bindSettings(ctx);
  }

  function watchTabActivation(ctx) {
    var shell = ctx.root.closest('[data-settlement-active-tab]');
    if (!shell || typeof MutationObserver !== 'function') { ensureLoaded(ctx); return; }
    if (shell.getAttribute('data-settlement-active-tab') === TAB_KEY) ensureLoaded(ctx);
    ctx.observer = new MutationObserver(function () {
      var on = shell.getAttribute('data-settlement-active-tab') === TAB_KEY;
      if (on) ensureLoaded(ctx); else if (ctx.state.panelKey) P.closePanel(ctx);
    });
    ctx.observer.observe(shell, { attributes: true, attributeFilter: ['data-settlement-active-tab'] });
  }

  function mount(root) {
    if (!root || root.dataset.settlementIpMounted === '1') return;
    var month = P.defaultMonth();
    var ctx = {
      root: root, els: collectEls(root), observer: null, year: null,
      urls: {
        month: root.getAttribute('data-settlement-ip-month-api'),
        year: root.getAttribute('data-settlement-ip-year-api') || '/api/installer-pay/year',
        settings: root.getAttribute('data-settlement-ip-settings-api'),
        freight: root.getAttribute('data-settlement-ip-freight-api'),
        entries: root.getAttribute('data-settlement-ip-entries-api'),
        issues: root.getAttribute('data-settlement-ip-issues-api'),
        distances: root.getAttribute('data-settlement-ip-distances-api'),
      },
      state: {
        mode: 'month', year: month.slice(0, 4), month: month, day: '', picked: null, status: 'all', query: '', view: 'all',
        data: null, names: [], workDays: [], order: [], panelKey: null, seq: 0, loaded: false, shown: false,
      },
    };
    if (!ctx.els.month || !ctx.els.rows || !ctx.els.panel || !ctx.els.kpis) return;
    if (P.urlRead) P.urlRead(ctx);   // 주소에 담아 둔 화면 상태(기간 · 시공자 · 열린 창)를 되살린다
    root.dataset.settlementIpMounted = '1';
    ctx.reload = function () { return load(ctx); };
    mounts.push(ctx);
    bind(ctx);
    watchTabActivation(ctx);
  }

  var graceTimer = null, graceOver = false;
  function mountAll() {
    if (!needed()) return;
    if (!optionalReady() && !graceOver) {   // 늦게 실리는 선택 조각은 잠깐 기다린다
      if (!graceTimer) graceTimer = setTimeout(function () { graceOver = true; mountAll(); }, GRACE_MS);
      return;
    }
    for (var i = mounts.length - 1; i >= 0; i -= 1) {   // 스왑으로 사라진 화면의 옵저버를 남기지 않는다
      if (mounts[i].root.isConnected) continue;
      if (mounts[i].observer) mounts[i].observer.disconnect();
      mounts.splice(i, 1);
    }
    document.querySelectorAll(ROOT_SELECTOR).forEach(mount);
  }
  P.mountAll = mountAll;
  P.table = true;

  // 전역(document) 리스너는 싱글톤 뒤에서 1회만 — 프래그먼트 재실행 때 중복 누적 금지(perf G4).
  if (!window.__FOMS_SETTLEMENT_INSTALLER_PAY_BOUND) {
    window.__FOMS_SETTLEMENT_INSTALLER_PAY_BOUND = true;
    var onSwap = function () { if (typeof P.mountAll === 'function') P.mountAll(); };
    document.addEventListener('foms:main-content-swapped', onSwap);
    document.addEventListener('foms:erp-shell-fragment-swapped', onSwap);
    document.addEventListener('DOMContentLoaded', onSwap);
  }
  mountAll();
})();
