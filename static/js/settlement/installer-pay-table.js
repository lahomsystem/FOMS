/**
 * 정산 대시보드 · 탭 "설치 시공비" — 진입점(마운트 · 조회 · 위 줄 · 합계 카드 · 사람별 표) (설계서 §5.4).
 *
 * 한 사람이 한 줄이다. 사람은 지급 방식(3.3% / 세금계산서)으로 묶어 보여 주고, 줄을 누르면 오른쪽에 내역 창이 열린다.
 * - 첫 조회는 **탭이 열릴 때**다. 루트 속성 `data-settlement-active-tab` 을 관찰한다(commission.js 와 같은 방식).
 * - 셸의 기간 바는 따르지 않는다 — 시공비는 달 하나 단위라 위 줄의 달 칸이 그 일을 한다(CSS 가 기간 바를 감춘다).
 * - 숫자는 전부 서버가 준 것이다. 묶음 소계 · 전체 합계도 서버 `summary` 를 그대로 쓴다.
 * - 리스너는 이 탭 루트 안 위임이다. 전역 리스너는 스왑 재마운트용 3개를 싱글톤 뒤에서 한 번만 단다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var ROOT_SELECTOR = '[data-foms-settlement-installer-pay]';
  var TAB_KEY = 'installer-pay';
  var GROUP_ORDER = ['WITHHOLD_3_3', 'VAT_10', 'NONE', 'UNSET'];
  var GROUP_NOTES = { WITHHOLD_3_3: '합계에서 3.3%를 떼고 드립니다', VAT_10: '부가세 10%를 더해 세금계산서를 받습니다' };
  var COLS = 10;
  var mounts = P.mounts = P.mounts || [];

  function partsReady() { return !!(P.core && P.rules && P.settings && P.extra && P.override && P.issues && P.detail && P.close && P.adjust && P.charts); }

  function collectEls(root) {
    var q = function (sel) { return root.querySelector(sel); };
    return {
      month: q('[data-settlement-ip-month]'), day: q('[data-settlement-ip-day]'), worker: q('[data-settlement-ip-worker]'),
      msg: q('[data-settlement-ip-msg]'), loading: q('[data-settlement-ip-loading]'), empty: q('[data-settlement-ip-empty]'),
      content: q('[data-settlement-ip-content]'), kpis: q('[data-settlement-ip-kpis]'), rows: q('[data-settlement-ip-rows]'),
      foot: q('[data-settlement-ip-foot]'), panel: q('[data-settlement-ip-panel]'), sbackdrop: q('[data-settlement-ip-sbackdrop]'),
      sbody: q('[data-settlement-ip-settings-body]'), smsg: q('[data-settlement-ip-settings-msg]'), issues: q('[data-settlement-ip-issues]'),
    };
  }

  function showState(ctx, kind, text) {
    P.hide(ctx.els.loading, kind !== 'loading');
    P.hide(ctx.els.empty, kind !== 'empty');
    P.hide(ctx.els.content, kind !== 'table');
    if (kind === 'empty') ctx.els.empty.textContent = text || '';
  }

  /* ═══════════════ 위 줄 ═══════════════ */

  function fillDays(ctx) {
    var sel = ctx.els.day, n = P.daysInMonth(ctx.state.month);
    sel.textContent = '';
    var all = el('option', '', '달 전체'); all.value = ''; sel.appendChild(all);
    for (var d = 1; d <= n; d += 1) {
      var o = el('option', '', d + '일'); o.value = ctx.state.month + '-' + String(d).padStart(2, '0'); sel.appendChild(o);
    }
    sel.value = ctx.state.day;
  }

  function fillWorkers(ctx) {
    var sel = ctx.els.worker;
    sel.textContent = '';
    var all = el('option', '', '모두'); all.value = ''; sel.appendChild(all);
    ctx.state.names.forEach(function (name) { var o = el('option', '', name); o.value = name; sel.appendChild(o); });
    sel.value = ctx.state.worker;
  }

  /* ═══════════════ 그리기 ═══════════════ */

  function kpi(label, value, sub, cls, tag) {
    var k = el(tag || 'div', 's-ip-kpi' + (cls ? ' ' + cls : ''));
    if (tag === 'button') k.type = 'button';
    add(k, el('div', 's-ip-kpi-k', label), el('div', 's-ip-kpi-v', value), el('div', 's-ip-kpi-s', sub));
    return k;
  }

  function renderKpis(ctx) {
    var s = ctx.state.data.summary || {}, box = ctx.els.kpis;
    box.textContent = '';
    var left = Number(s.checks || 0);
    var alert = kpi('확인 필요', won(left) + '건', left ? (ctx.state.onlyChecks ? '눌러서 전체 보기' : '눌러서 해당 시공자만 보기') : '모두 고쳤습니다', 's-ip-kpi--alert', 'button');
    alert.setAttribute('data-settlement-ip-checks', '1');
    alert.setAttribute('aria-pressed', String(ctx.state.onlyChecks));
    alert.disabled = !left && !ctx.state.onlyChecks;
    add(box, kpi('지급할 합계', won(s.total) + '원', '시공비 + 5자 채움 + 운임 + 추가 · 달 전체', 's-ip-kpi--main'),
      kpi('실지급액 합계', won(s.pay) + '원', '세금을 반영한 금액 · 달 전체'),
      kpi('시공자', won(s.people) + '명', '이 달에 일한 기사님'), alert);
  }

  function groupKey(p) { return GROUP_ORDER.indexOf(p.tax_type) >= 0 ? p.tax_type : 'UNSET'; }

  function visiblePeople(ctx) {
    var st = ctx.state;
    return (st.data.people || []).filter(function (p) {
      if (st.data.closed) return true;
      if (st.day && !(p.days || []).length) return false;
      if (st.onlyChecks && !(p.checks || []).length) return false;
      return true;
    });
  }

  function textCell(cls, text) { return el('td', cls, text); }

  function personRow(p, ctx) {
    var tr = el('tr', 's-ip-person');
    tr.setAttribute('data-settlement-ip-row', p.worker_key);
    var days = p.days || [];
    var units = days.reduce(function (s, d) { return s + Number(d.units || 0); }, 0);   // 보이는 합(돈 셈 아님)
    var nameTd = el('td', 's-ip-name');
    var btn = el('button', 's-ip-namebtn', p.worker);
    btn.type = 'button'; btn.setAttribute('data-settlement-ip-open', p.worker_key);
    add(nameTd, btn);
    if ((p.checks || []).length) add(nameTd, ' ', P.chip('확인 ' + p.checks.length + '건', 'warn', p.checks.join(' · ')));
    var tax = groupKey(p);
    var pay = el('td', '');
    pay.appendChild(P.chip(P.TAX_CHIPS[tax], tax === 'UNSET' ? 'warn' : 'info'));
    var extra = el('td', 's-ops-num', p.extras == null ? '—' : won(p.extras));
    if (Number(p.adjustment)) add(extra, el('span', 's-ip-small', '조정 ' + won(p.adjustment)));
    var total = el('td', 's-ops-num s-ip-total');
    add(total, el('b', '', won(p.total)));
    var net = el('td', 's-ops-num');
    add(net, el('b', '', p.pay == null ? '—' : won(p.pay)));
    add(tr, nameTd, pay, textCell('s-ops-num', p.days ? days.length + '일' : '—'),
      textCell('s-ops-num', p.days ? units.toFixed(1) + '자' : '—'),
      textCell('s-ops-num', won(p.construction)), textCell('s-ops-num', won(p.freight)), extra, total, net);
    if (P.decoratePerson) P.decoratePerson(ctx, p, tr, nameTd);   // ③ 확인 끝 · 돈 드림 칸(installer-pay-close.js)
    return tr;
  }

  function sumRow(label, total, pay, cls) {
    var tr = el('tr', cls);
    var first = el('td', '', label); first.colSpan = 8;
    add(tr, first, el('td', 's-ops-num', won(total)), el('td', 's-ops-num', won(pay)));
    return tr;
  }

  function renderRows(ctx) {
    var st = ctx.state, rows = ctx.els.rows, foot = ctx.els.foot, data = st.data;
    var filtered = !!(st.day || st.worker || st.onlyChecks);
    var list = visiblePeople(ctx);
    rows.textContent = ''; foot.textContent = ''; st.order = [];
    if (!list.length) {
      var td = el('td', 's-empty', st.onlyChecks ? '확인이 필요한 시공자가 없습니다.' : '조건에 맞는 시공자가 없습니다.');
      td.colSpan = COLS; add(rows, add(el('tr'), td));
      return;
    }
    GROUP_ORDER.forEach(function (key) {
      var g = list.filter(function (p) { return groupKey(p) === key; })
        .sort(function (a, b) { return Number(b.total || 0) - Number(a.total || 0); });
      if (!g.length) return;
      var head = el('td', '', P.TAX_LABELS[key] + ' (' + g.length + '명)');
      head.colSpan = COLS;
      if (GROUP_NOTES[key]) add(head, el('span', 's-ip-gsub', GROUP_NOTES[key]));
      add(rows, add(el('tr', 's-ip-ghead'), head));
      g.forEach(function (p) { st.order.push(p.worker_key); rows.appendChild(personRow(p, ctx)); });
      var sum = data.summary && data.summary.groups && data.summary.groups[key];
      if (sum && !filtered) rows.appendChild(sumRow(P.TAX_LABELS[key] + ' 소계 (' + sum.people + '명)', sum.total, sum.pay, 's-ip-subt'));
    });
    if (!filtered && data.summary) foot.appendChild(sumRow('전체 (' + data.summary.people + '명)', data.summary.total, data.summary.pay, 's-ip-grand'));
    P.markOpenRow(ctx);
  }

  P.markOpenRow = function (ctx) {
    ctx.els.rows.querySelectorAll('tr[data-settlement-ip-row]').forEach(function (tr) {
      tr.classList.toggle('is-open', tr.getAttribute('data-settlement-ip-row') === ctx.state.panelKey);
    });
  };

  function renderAll(ctx) {
    var st = ctx.state;
    ctx.els.msg.hidden = !st.data.closed;
    if (st.data.closed) ctx.els.msg.textContent = '마감한 달입니다. 마감 때 굳힌 금액을 보여 드립니다.';
    renderKpis(ctx);
    renderRows(ctx);
    if (P.renderClose) P.renderClose(ctx);
    if (st.panelKey) P.renderPanel(ctx);
  }

  /* ═══════════════ 조회 ═══════════════ */

  /** 늦게 온 옛 응답은 버린다(seq). */
  async function load(ctx) {
    var st = ctx.state;
    if (!P.monthOk(st.month)) return;
    var seq = ++st.seq;
    if (!st.data) showState(ctx, 'loading');
    var q = new URLSearchParams({ month: st.month });
    if (st.day) q.set('day', st.day);
    if (st.worker) q.set('worker', st.worker);
    try {
      var body = await P.request('GET', ctx.urls.month + '?' + q.toString());
      if (seq !== st.seq) return;
      st.data = body.data || {};
      if (!st.day && !st.worker) {
        st.names = (st.data.people || []).map(function (p) { return p.worker; });
        fillWorkers(ctx);
      }
      if (!(st.data.people || []).length && !st.day && !st.worker) { showState(ctx, 'empty', st.data.settings_version === 0 ? '시공비 설정을 아직 저장하지 않았습니다. 오른쪽 위 [시공비 설정]에서 단가와 기사님을 먼저 넣어 주세요.' : '이 달에는 시공 내역이 없습니다.'); P.closePanel(ctx); return; }
      showState(ctx, 'table');
      renderAll(ctx);
      P.loadIssues(ctx);
    } catch (err) {
      if (seq !== st.seq) return;
      st.data = null; st.loaded = false;   // 다음에 탭을 열 때 다시 시도한다
      P.closePanel(ctx);
      showState(ctx, 'empty', err.message);
    }
  }

  function ensureLoaded(ctx) {
    if (ctx.state.loaded) return;
    ctx.state.loaded = true;
    load(ctx);
  }

  function bind(ctx) {
    var els = ctx.els;
    els.month.addEventListener('change', function () {
      if (!P.monthOk(els.month.value)) return;
      Object.assign(ctx.state, { month: els.month.value, day: '', worker: '', onlyChecks: false, data: null, names: [] });
      P.closePanel(ctx); fillDays(ctx); fillWorkers(ctx); load(ctx);
    });
    els.day.addEventListener('change', function () { ctx.state.day = els.day.value; load(ctx); });
    els.worker.addEventListener('change', function () { ctx.state.worker = els.worker.value; load(ctx); });
    ctx.root.addEventListener('click', function (e) {
      var open = e.target.closest('[data-settlement-ip-open]');
      if (open) { P.openPanel(ctx, open.getAttribute('data-settlement-ip-open')); return; }
      var row = e.target.closest('tr[data-settlement-ip-row]');
      if (row && !e.target.closest('button, a, input, label')) { P.openPanel(ctx, row.getAttribute('data-settlement-ip-row')); return; }
      if (e.target.closest('[data-settlement-ip-checks]')) { ctx.state.onlyChecks = !ctx.state.onlyChecks; renderAll(ctx); return; }
    });
    P.bindDetail(ctx);
    P.bindSettings(ctx);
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
    root.dataset.settlementIpMounted = '1';
    var ctx = {
      root: root, els: collectEls(root), observer: null,
      urls: {
        month: root.getAttribute('data-settlement-ip-month-api'),
        settings: root.getAttribute('data-settlement-ip-settings-api'),
        freight: root.getAttribute('data-settlement-ip-freight-api'),
        entries: root.getAttribute('data-settlement-ip-entries-api'),
        issues: root.getAttribute('data-settlement-ip-issues-api'),
        distances: root.getAttribute('data-settlement-ip-distances-api'),
      },
      state: { month: P.defaultMonth(), day: '', worker: '', data: null, names: [], order: [], panelKey: null, onlyChecks: false, seq: 0, loaded: false },
    };
    if (!ctx.els.month || !ctx.els.rows || !ctx.els.panel) return;
    ctx.reload = function () { return load(ctx); };
    mounts.push(ctx);
    ctx.els.month.value = ctx.state.month;
    fillDays(ctx);
    bind(ctx);
    watchTabActivation(ctx);
  }

  function mountAll() {
    if (!partsReady()) return;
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
