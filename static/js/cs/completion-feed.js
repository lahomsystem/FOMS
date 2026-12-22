/**
 * 완료 탭 — 불러오기 · 상태 · 폰 화면 갈래(시안 ① 시공 기사 · ④ 영업 · ⑤ 관리자) · 단추 연결.
 * 그리기 조각은 completion-cards.js / completion-desk.js / completion-viewer.js 에 있다(먼저 실린다).
 * 서버(/api/orders/completion)가 보는 사람별 범위 · 최근 30일 · 이번 주 숫자를 정해 준다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var rootEl = document.querySelector('.erp-completion[data-completion-view]');
  if (!rootEl) return;

  var DONE = { CS: 1, COMPLETED: 1, AS_COMPLETED: 1 };
  var view = rootEl.dataset.completionView || 'boss';
  var state = {
    view: view,
    canUpload: rootEl.dataset.canUpload === 'true',
    canFinance: rootEl.dataset.canFinance === 'true',
    directUpload: rootEl.dataset.directUpload === 'true',
    tab: view === 'sales' ? 'week' : 'today',
    orders: [],
    older: [], visits: [], olderVisits: [],
    olderLoaded: false,
    today: '',
    week: { total: 0, done: 0, as: 0, left: 0, label: '' },
    worker: '',
    manager: '',
    day: 'all'
  };
  ns.state = state;

  var pageParams = new URLSearchParams(window.location.search);
  var apiParams = new URLSearchParams();
  var datasetSearchQ = String(rootEl.dataset.searchQ || '').trim();
  var datasetFocusOrder = String(rootEl.dataset.focusOrder || '').trim();
  var searchQ = datasetSearchQ || (pageParams.get('q') || pageParams.get('search') || '').trim();
  var focusOrderParam = datasetFocusOrder || (pageParams.get('focus_order') || '').trim();
  var mineParam = (pageParams.get('mine') || '').trim();
  if (searchQ) apiParams.set('q', searchQ);
  if (focusOrderParam && !(!searchQ && ns.openPhoneFocus && ns.openPhoneFocus(focusOrderParam, mineParam))) { apiParams.set('focus_order', focusOrderParam); if (pageParams.get('from_alert') === '1') apiParams.set('from_alert', '1'); }  // 폰은 목록 평소대로 + 그 집 사진 창만 바로 연다 · 알림으로 오면 협력사 거르기를 쉰다
  if (mineParam) apiParams.set('mine', mineParam);

  /** 본 시공일 줄(completion-day-rows.js): 시공 뒤 AS 접수 집도 시공 완료 줄로 보이고 'AS 접수' 배지를 단다(사장님 12-22). 끝남 숫자(isDone)에는 안 센다. */
  function mainFinished(o) { return ns.hasMain(o); }
  function isDone(o) { return !!DONE[o.status] && !o.remake; }
  function isAsOpen(o) { return o.status === 'AS_RECEIVED'; }
  ns.isDone = isDone; ns.isAsOpen = isAsOpen;

  /** 끝난 날(목록 날짜 · 정렬): AS 끝은 AS 끝난 날, 그 밖은 시공일 → 없으면 완료 누른 날(사장님 2026-12-21 "업로드 일자가 아닌 시공일 기준"). */
  function doneIso(o) {
    if (o._visit || o._main) return o._visit ? o.visit_date : ns.mainIso(o);
    if (o.status === 'AS_COMPLETED' && o.as_completed_date) return String(o.as_completed_date).slice(0, 10);
    return String(o.construction_iso || '').slice(0, 10) || (o.completed_at || '').slice(0, 10);
  }
  ns.doneIso = doneIso;
  function doneToday(o) { return (isDone(o) || mainFinished(o) || (isAsOpen(o) && ns.builtBefore(o))) && doneIso(o) === state.today; }
  ns.dayWord = function (iso) {
    if (!iso) return '-';
    if (iso === state.today) return '오늘';
    var y = new Date(state.today + 'T00:00:00');
    y.setDate(y.getDate() - 1);
    var yIso = y.getFullYear() + '-' + ('0' + (y.getMonth() + 1)).slice(-2) + '-' + ('0' + y.getDate()).slice(-2);
    return iso === yIso ? '어제' : iso.slice(5, 10);
  };
  function byDoneDesc(a, b) { return doneIso(b).localeCompare(doneIso(a)) || b.id - a.id; }
  /** 오늘 카드는 끝낸 시각 순서(시안 ① 72-101: 13:31 → 14:05). */
  function doneStamp(o) {
    var at = String(o.completed_at || '');
    return doneIso(o) + ' ' + (at.slice(0, 10) === doneIso(o) ? at.slice(11, 16) : '');
  }
  function byStampAsc(a, b) { return doneStamp(a).localeCompare(doneStamp(b)) || a.id - b.id; }

  function allOrders() { return state.orders.concat(state.older); }
  ns.findOrder = function (id) {
    id = Number(id);
    return allOrders().filter(function (o) { return o.id === id; })[0] || null;
  };
  ns.doneList = function () { return allOrders().filter(isDone).sort(byDoneDesc); };
  ns.asOpenList = function () { return state.orders.filter(isAsOpen); };
  /** 완료(AS 빼고): day = 'all' 이면 이번 주, 아니면 그날 끝난 것(시안 cmp-order-mock ① · ③). */
  ns.mainDone = function (day) {
    var rows = allOrders().filter(function (o) { return mainFinished(o) && (!day || (day === 'all' ? o.this_week : ns.mainIso(o) === day)); }).map(ns.mainView).sort(byDoneDesc);
    return ns.withVisits(rows, day);
  };
  ns.mainDoneCount = function (iso) { return allOrders().filter(function (o) { return mainFinished(o) && ns.mainIso(o) === iso; }).length + ns.visitCount(iso); };
  ns.asDoneWeek = function () {
    return state.orders.filter(function (o) { return o.status === 'AS_COMPLETED' && (o.this_week || doneIso(o) === state.today); });
  };
  /** 달력에서 고른 날이 최근 30일보다 앞이면 지난 것을 한 번 더 불러온다. */
  ns.needOlder = function (iso) { return !state.olderLoaded && iso < ns.shiftIso(state.today, -30); };

  function el(sel) { return rootEl.querySelector(sel); }
  function renderTabs() {
    var box = el('[data-cmp-tabs]');
    if (!box) return;
    var firstCount = view === 'sales'
      ? state.orders.filter(function (o) { return isDone(o) && o.this_week; }).length
      : state.orders.filter(doneToday).length;
    var counts = { today: firstCount, week: firstCount, as: ns.asOpenList().length, remake: ns.remakeList ? ns.remakeList().length : 0, done: ns.doneList().length };
    box.querySelectorAll('[data-tab]').forEach(function (btn) {
      var key = btn.getAttribute('data-tab');
      var num = btn.querySelector('.foms-cmp-tab__num');
      if (num) num.textContent = String(counts[key] || 0);
      btn.classList.toggle('is-active', key === state.tab);
      btn.setAttribute('aria-pressed', key === state.tab ? 'true' : 'false');
    });
  }

  function renderRing() {
    var box = el('[data-cmp-ring]');
    if (!box) return;
    var w = state.week;
    if (view === 'sales') { box.hidden = true; return; }
    var boss = view === 'boss';
    var parts = boss
      ? [{ n: w.done, color: '#3dd3ae', label: '완료' }, { n: w.left, color: '#6fa3ee', label: '남음', cls: 'is-wait' }, { n: w.as, color: '#ee6a86', label: 'AS', cls: 'is-as' }]
      : [{ n: w.done, color: '#3dd3ae', label: '끝남' }, { n: w.as, color: '#ee6a86', label: 'AS', cls: 'is-as' }];
    var headline = !w.total ? '이번 주 시공이 아직 없습니다'
      : boss ? '시공 ' + w.total + '곳 가운데 ' + w.done + '곳이 완료됐습니다'
        : '이번 주 ' + w.total + '곳 가운데 ' + w.done + '곳이 끝났습니다';
    box.innerHTML = ns.ringHtml({ total: w.total, done: w.done, parts: parts, centerLabel: boss ? '완료' : '끝남', range: w.label, headline: headline });
  }

  function listBox(rowsHtml, cls) { return '<div class="foms-cmp-list' + (cls ? ' ' + cls : '') + '">' + rowsHtml + '</div>'; }
  function empty(text) { return '<p class="foms-cmp-empty">' + ns.esc(text) + '</p>'; }
  /** 시안 cmp-order-mock ② : '오늘' 탭의 끝난 것은 오늘 카드와 겹치지 않게 어제 것부터, 날짜별로 묶는다. */
  function doneSection(first, skipToday) {
    var rows = ns.withVisits(ns.doneList().concat(ns.mainExtraRows()));
    if (skipToday) rows = rows.filter(function (o) { return doneIso(o) !== state.today; });
    var html = ns.secHead('끝난 것', '날짜별', first);
    html += rows.length ? ns.dayGroupsHtml(rows, state.today, function (o) { return o._visit ? ns.visitPhoneRow(o) : o._main ? ns.mainDayRow(o) : ns.doneRow(o, ''); }, 'foms-cmp-list') : empty('끝난 것이 없습니다');
    return html;
  }

  function fieldHtml() {
    var html = '';
    var showAll = state.tab === 'today';
    if (showAll) {
      var todays = state.orders.filter(doneToday).sort(byStampAsc);
      var visitsToday = ns.withVisits([], state.today), n = todays.length + visitsToday.length;  // 오늘 다녀온 AS · 미완료 줄도 오늘 칸에(12-22 U7)
      html += ns.secHead('오늘 끝낸 것', n + '건', true) + (n ? todays.map(function (o) { return ns.cardToday(o, state.canUpload); }).join('') + (visitsToday.length ? listBox(visitsToday.map(ns.visitPhoneRow).join(''), '') : '') : empty('오늘 끝낸 집이 아직 없습니다'));
    }
    if (showAll || state.tab === 'done') html += doneSection(!showAll, showAll);
    if (showAll || state.tab === 'as') {
      var asRows = ns.asOpenList();
      html += ns.secHead('가야 할 AS', asRows.length + '건', showAll ? 'gap' : true);
      html += asRows.length ? asRows.map(ns.cardAsField).join('') : empty('가야 할 AS 가 없습니다');
    }
    return html;
  }

  function salesHtml() {
    var html = '';
    if (state.tab === 'week') {
      var week = state.orders.filter(function (o) { return isDone(o) && o.this_week; }).sort(byDoneDesc);
      html += ns.secHead('이번 주 시공 끝난 고객', week.length + '건', true);
      html += week.length ? week.map(ns.cardSalesWeek).join('') : empty('이번 주에 시공이 끝난 고객이 없습니다');
    }
    if (state.tab === 'week' || state.tab === 'as') {
      var asRows = ns.asOpenList();
      html += ns.secHead('AS 진행 중', asRows.length + '건', state.tab === 'as');
      html += asRows.length ? asRows.map(ns.cardSalesAs).join('') : empty('진행 중인 AS 가 없습니다');
    }
    if (state.tab === 'done') html += doneSection(true);
    return html;
  }

  /** 시안 cmp-order-mock ① : 완료(날짜 단추 · 날짜별 묶음)가 위, AS 가 아래. */
  function bossHtml() {
    var done = ns.mainDone(state.day);
    var html = ns.secHead('완료', ns.doneCountLabel(done, state.day === 'all'), true);
    html += ns.dayNavHtml({ today: state.today, sel: state.day, count: ns.mainDoneCount, attr: 'data-cmp-day' });
    html += done.length ? ns.dayGroupsHtml(done, state.today, function (o) {
      if (o._visit) return ns.visitPhoneRow(o);
      var sub = [ns.firstWorker(o), o.manager_name && o.manager_name !== '-' ? '영업 ' + o.manager_name : ''].filter(Boolean).join(' · ') || '-';
      return ns.bossRow(o, sub, ns.photoChip(o.photo_count || 0) + ns.asBadge(o), 'construction');
    }, 'foms-cmp-list is-done-top is-boss') : empty(state.day === 'all' ? '이번 주에 완료된 시공이 없습니다' : '이날 완료된 시공이 없습니다');
    var asOpen = ns.asOpenList();
    var asDone = ns.asDoneWeek();
    var asRows = asOpen.map(function (o) {
      var sub = [(o.as_visit_date ? o.as_visit_date.slice(5, 10) + ' 방문' : '방문 날짜 미정'), ns.firstWorker(o), ns.asText(o)].filter(Boolean).join(' · ');
      return ns.bossRow(o, sub, '<span class="foms-cmp-chip is-alert">AS 접수</span>', 'as');
    }).concat(asDone.map(function (o) {
      var sub = [ns.dayWord(doneIso(o)), ns.firstWorker(o), ns.asText(o)].filter(Boolean).join(' · ');
      return ns.bossRow(o, sub, '<span class="foms-cmp-chip">AS 끝 · 사진 ' + ((o.photo_count || 0) + (o.as_photo_count || 0)) + '</span>', 'construction');
    }));
    html += (ns.remakeHtml ? ns.remakeHtml('boss') : '') + ns.secHead('AS', '접수 ' + asOpen.length + ' · 끝 ' + asDone.length, 'gap');
    html += asRows.length ? listBox(asRows.join(''), 'is-as-top is-boss') : empty('AS 가 없습니다');
    return html;
  }

  function renderPhone() {
    renderTabs();
    renderRing();
    var box = document.getElementById('erp-completion-list');
    if (box) box.innerHTML = (view === 'boss' ? bossHtml() : view === 'sales' ? salesHtml() : fieldHtml()) + (view !== 'boss' && ns.remakeHtml ? ns.remakeHtml(view, state.tab) : '');
    var more = el('[data-cmp-more]');
    if (more) more.hidden = view === 'boss' || state.olderLoaded || (view === 'sales' && state.tab !== 'done') || state.tab === 'as' || state.tab === 'remake' || !!searchQ;
  }

  function renderAll() {
    renderPhone();
    if (ns.renderDesk) ns.renderDesk(rootEl, state);
    if (focusOrderParam && ns.focusOrder) ns.focusOrder(rootEl, focusOrderParam);
  }
  ns.render = renderAll;

  function buildUrl(period) {
    var p = new URLSearchParams(apiParams.toString());
    if (!searchQ && !apiParams.has('focus_order')) p.set('period', period);
    if (state.worker) p.set('worker', state.worker);
    if (state.manager) p.set('manager', state.manager);
    return '/api/orders/completion?' + p.toString();
  }

  function fillOptions(options) {
    [['[data-cmp-worker]', options.workers || [], 'worker'], ['[data-cmp-manager]', options.managers || [], 'manager']].forEach(function (cfg) {
      rootEl.querySelectorAll(cfg[0]).forEach(function (sel) {
        var html = '<option value="">전체</option>';
        cfg[1].forEach(function (name) { html += '<option value="' + ns.attr(name) + '">' + ns.esc(name) + '</option>'; });
        sel.innerHTML = html;
        sel.value = state[cfg[2]];
      });
    });
  }

  function showError(text) {
    var box = document.getElementById('erp-completion-list');
    if (box) box.innerHTML = empty(text);
  }

  async function load(period) {
    try {
      var res = await fetch(buildUrl(period), { credentials: 'same-origin' });
      var data = await res.json();
      if (!res.ok || !data.success || !Array.isArray(data.orders)) {
        showError('목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.');
        return;
      }
      var meta = data.data || {};
      state.today = meta.today || state.today;
      if (meta.week) state.week = meta.week;
      if (period === 'older') {
        state.older = data.orders;
        state.olderVisits = (data.as_visits || []).concat(data.work_days || []);  // 미완료로 다녀온 날도 같은 줄로
        state.olderLoaded = true;
      } else {
        state.orders = data.orders;
        state.visits = (data.as_visits || []).concat(data.work_days || []);
        if (meta.options && (!state.worker && !state.manager)) fillOptions(meta.options);
      }
      renderAll();
    } catch (err) {
      console.error('completion list load error', err);
      showError('목록을 불러오는 중 문제가 생겼습니다.');
    }
  }
  ns.reload = function () {
    state.older = []; state.olderVisits = []; state.olderLoaded = false;
    return load('recent');
  };

  rootEl.addEventListener('click', function (event) {
    var tab = event.target.closest('[data-cmp-tabs] [data-tab]');
    if (tab) { state.tab = tab.getAttribute('data-tab'); renderPhone(); return; }
    var dayBtn = event.target.closest('[data-cmp-day]');
    if (dayBtn) { state.day = dayBtn.getAttribute('data-cmp-day'); renderPhone(); return; }
    if (event.target.closest('[data-cmp-more]')) { load('older'); return; }
    var viewBtn = event.target.closest('[data-cmp-view]');
    if (viewBtn && !viewBtn.disabled && ns.openViewer) {
      ns.openViewer(ns.findOrder(viewBtn.getAttribute('data-cmp-view')), viewBtn.getAttribute('data-kind') || 'construction', parseInt(viewBtn.getAttribute('data-index') || '0', 10));
      return;
    }
    var up = event.target.closest('[data-cmp-upload]');
    if (up && ns.pickUpload) { ns.pickUpload(ns.findOrder(up.getAttribute('data-cmp-upload'))); return; }
    var asBtn = event.target.closest('[data-cmp-as]');
    if (asBtn && ns.openAsSheet) { ns.openAsSheet(ns.findOrder(asBtn.getAttribute('data-cmp-as'))); return; }
    var settle = event.target.closest('[data-action="open-settlement-modal"]');
    if (settle && ns.openSettlement) ns.openSettlement(settle.getAttribute('data-order-id'));
  });

  ns.pickDay = function (iso, apply) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return;
    apply(iso);
    if (ns.needOlder(iso)) load('older'); else renderAll();
  };
  rootEl.addEventListener('change', function (event) {
    var pick = event.target.closest('[data-cmp-day-pick]');
    if (pick) { ns.pickDay(pick.value, function (iso) { state.day = iso; }); return; }
    var sel = event.target.closest('[data-cmp-worker], [data-cmp-manager]');
    if (!sel) return;
    var key = sel.hasAttribute('data-cmp-worker') ? 'worker' : 'manager';
    state[key] = sel.value;
    rootEl.querySelectorAll(key === 'worker' ? '[data-cmp-worker]' : '[data-cmp-manager]').forEach(function (s) { s.value = sel.value; });
    ns.reload();
  });

  if (ns.bindDesk) ns.bindDesk(rootEl);
  load('recent');
})();
