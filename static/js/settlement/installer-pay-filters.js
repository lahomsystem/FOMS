/**
 * 정산 대시보드 · 탭 "설치 시공비" — 거르기 줄(시안 1022 syncFilters · 1045 wireBase).
 *
 * 기간 [연][월][일] · 연/월/일 고르기 · [이번 달][지난달] · 시공자 여러 명 고르기 · 시공 끝 · 톱니 설정,
 * 그리고 표 머리의 이름 찾기 · [전체][확인 안 한 사람만].
 * - 서버에 다시 묻는 것: 기간 · 연 · 월 · 일 · 시공 끝(P.reload).
 * - 화면에서만 거르는 것: 시공자 고르기(P.redraw — 숫자 칸까지), 이름 찾기 · 보기(P.redrawList — 표만).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el;

  var MONTHS_BACK = 24, FIRST_YEAR = 2024;

  function thisMonth() {
    var d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
  }
  function today() {
    var d = new Date();
    return thisMonth() + '-' + String(d.getDate()).padStart(2, '0');
  }
  function option(sel, value, text) { var o = el('option', '', text); o.value = value; sel.appendChild(o); }
  function dayLabel(d) { return P.shortDay(d) + ' (' + P.weekday(d) + ')'; }
  function q(ctx, name) { return ctx.root.querySelector('[data-settlement-ip-' + name + ']'); }

  /** 연 · 월 고르기 칸을 채운다 — 이번 달부터 두 해 전까지, 지금 보는 달 · 해는 늘 넣는다. */
  function fillYearMonth(ctx) {
    var st = ctx.state, ys = ctx.els.year, ms = ctx.els.month, now = new Date();
    if (ms) {
      ms.textContent = '';
      var seen = {}, d = new Date(now.getFullYear(), now.getMonth(), 1);
      for (var i = 0; i <= MONTHS_BACK; i += 1) {
        var v = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
        seen[v] = true;
        option(ms, v, d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월');
        d.setMonth(d.getMonth() - 1);
      }
      if (!seen[st.month]) option(ms, st.month, st.month.slice(0, 4) + '년 ' + parseInt(st.month.slice(5), 10) + '월');
      ms.value = st.month;
    }
    if (ys) {
      ys.textContent = '';
      var top = Math.max(now.getFullYear(), parseInt(st.year, 10) || 0);
      for (var y = top; y >= Math.min(FIRST_YEAR, parseInt(st.year, 10) || FIRST_YEAR); y -= 1) option(ys, String(y), y + '년');
      ys.value = String(st.year);
    }
  }

  /** 일 고르기 — 그 달에 일한 날만(시안 1046). 아직 모르면 그 달 모든 날. */
  function fillDays(ctx) {
    var st = ctx.state, sel = ctx.els.day;
    if (!sel) return;
    var days = (st.workDays || []).slice();
    if (!days.length) {
      for (var d = 1; d <= P.daysInMonth(st.month); d += 1) days.push(st.month + '-' + String(d).padStart(2, '0'));
    }
    if (st.day && days.indexOf(st.day) < 0) days.push(st.day);
    days.sort();
    sel.textContent = '';
    days.forEach(function (v) { option(sel, v, dayLabel(v)); });
    sel.value = st.day;
  }

  /** 일 보기로 들어갈 때 고를 날 — 오늘이 그 달이면 오늘, 아니면 마지막으로 일한 날, 그것도 없으면 1일. */
  P.defaultDay = function (ctx) {
    var st = ctx.state, days = st.workDays || [], t = today();
    if (t.slice(0, 7) === st.month && (!days.length || days.indexOf(t) >= 0)) return t;
    return days.length ? days[days.length - 1] : st.month + '-01';
  };

  /** 시공자 고르기 창 — 이름이 바뀔 때만 다시 만든다(열어 둔 창의 포커스를 지킨다). */
  function fillWorkers(ctx) {
    var st = ctx.state, pop = ctx.els.workersPop;
    if (!pop) return;
    var sig = st.names.join('\u0001');
    if (ctx.workersSig !== sig) {
      ctx.workersSig = sig;
      pop.textContent = '';
      if (!st.names.length) pop.appendChild(el('p', 's-ip-pop-empty', '이 기간에 일한 기사님이 없습니다.'));
      st.names.forEach(function (name) {
        var cb = el('input');
        cb.type = 'checkbox';
        cb.setAttribute('data-settlement-ip-worker-cb', name);
        P.add(pop, P.add(el('label'), cb, name));
      });
    }
    pop.querySelectorAll('[data-settlement-ip-worker-cb]').forEach(function (cb) {
      cb.checked = !st.picked || st.picked.indexOf(cb.getAttribute('data-settlement-ip-worker-cb')) >= 0;
    });
  }

  function workersText(st) {
    var all = st.names.length, n = st.picked ? st.picked.length : all;
    if (!st.picked || n === all) return all + '명 모두';
    if (!n) return '고른 사람 없음';
    return n <= 3 ? st.picked.join(' · ') : n + '명';
  }

  P.syncFilters = function (ctx) {
    var st = ctx.state, els = ctx.els, year = st.mode === 'year', cur = thisMonth();
    ctx.root.querySelectorAll('[data-settlement-ip-mode]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-settlement-ip-mode') === st.mode));
    });
    ctx.root.querySelectorAll('[data-settlement-ip-quick]').forEach(function (b) {
      var m = b.getAttribute('data-settlement-ip-quick') === 'this' ? cur : P.defaultMonth();
      b.setAttribute('aria-pressed', String(st.mode === 'month' && st.month === m));
    });
    ctx.root.querySelectorAll('[data-settlement-ip-view]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-settlement-ip-view') === st.view));
    });
    P.hide(els.year, !year);
    P.hide(els.month, st.mode !== 'month');
    P.hide(els.day, st.mode !== 'day');
    if (els.month) els.month.value = st.month;
    if (els.year) els.year.value = String(st.year);
    if (st.mode === 'day') fillDays(ctx);
    if (els.status) { els.status.value = st.status; els.status.disabled = year; }
    if (els.workersText) els.workersText.textContent = workersText(st);
    fillWorkers(ctx);
  };

  /** 기간을 바꾼다 — 연 · 월 · 일. 바꾼 뒤 서버에 다시 묻는다. */
  P.setMode = function (ctx, mode) {
    var st = ctx.state;
    if (['year', 'month', 'day'].indexOf(mode) < 0) return;
    st.mode = mode;
    if (mode === 'day') { if (!st.day || st.day.slice(0, 7) !== st.month) st.day = P.defaultDay(ctx); } else st.day = '';
    if (mode === 'year' && !st.year) st.year = st.month.slice(0, 4);
    if (mode === 'year' && P.hideIssues && st.ipOpen) P.hideIssues(ctx);
    if (mode === 'year' && st.panelKey) P.closePanel(ctx);
    P.syncFilters(ctx);
    P.reload(ctx);
  };

  /** 다른 달로 옮겨 다시 읽는다. 문의에서 바로 갈 때도 쓴다(installer-pay-url.js). */
  function setMonth(ctx, month) {
    var st = ctx.state;
    if (!P.monthOk(month)) return;
    if (month !== st.month) { st.month = month; st.workDays = []; st.data = null; st.names = []; if (st.panelKey) P.closePanel(ctx); }
    if (st.mode === 'year') st.mode = 'month';
    if (st.mode === 'day') st.day = P.defaultDay(ctx);
    fillYearMonth(ctx);
    P.syncFilters(ctx);
    return P.reload(ctx);
  }
  P.setMonth = setMonth;

  function onWorkerCheck(ctx) {
    var st = ctx.state, picked = [];
    ctx.els.workersPop.querySelectorAll('[data-settlement-ip-worker-cb]').forEach(function (cb) {
      if (cb.checked) picked.push(cb.getAttribute('data-settlement-ip-worker-cb'));
    });
    st.picked = picked.length === st.names.length ? null : picked;
    P.syncFilters(ctx);
    P.redraw(ctx);
  }

  P.bindFilters = function (ctx) {
    var els = ctx.els, st = ctx.state;
    fillYearMonth(ctx);
    P.syncFilters(ctx);
    ctx.root.addEventListener('click', function (e) {
      var m = e.target.closest('[data-settlement-ip-mode]');
      if (m) { P.setMode(ctx, m.getAttribute('data-settlement-ip-mode')); return; }
      var qk = e.target.closest('[data-settlement-ip-quick]');
      if (qk) { st.mode = 'month'; st.day = ''; setMonth(ctx, qk.getAttribute('data-settlement-ip-quick') === 'this' ? thisMonth() : P.defaultMonth()); return; }
      var vw = e.target.closest('[data-settlement-ip-view]');
      if (vw) { st.view = vw.getAttribute('data-settlement-ip-view'); P.syncFilters(ctx); P.redrawList(ctx); return; }
      if (e.target.closest('[data-settlement-ip-settings-open]')) {
        if (typeof P.openSettings === 'function') P.openSettings(ctx);
      }
    });
    if (els.month) els.month.addEventListener('change', function () { setMonth(ctx, els.month.value); });
    if (els.year) els.year.addEventListener('change', function () { st.year = els.year.value; P.reload(ctx); });
    if (els.day) els.day.addEventListener('change', function () { st.day = els.day.value; P.reload(ctx); });
    if (els.status) els.status.addEventListener('change', function () { st.status = els.status.value; P.reload(ctx); });
    if (els.workersPop) els.workersPop.addEventListener('change', function (e) {
      if (e.target.matches('[data-settlement-ip-worker-cb]')) onWorkerCheck(ctx);
    });
    if (els.query) els.query.addEventListener('input', function () { st.query = els.query.value; P.redrawList(ctx); });
  };

  P.ipFilterHooks = function (ctx) {
    return {
      year: q(ctx, 'year'), month: q(ctx, 'month'), day: q(ctx, 'day'), status: q(ctx, 'status'), query: q(ctx, 'q'),
      workersText: q(ctx, 'workers-text'), workersPop: q(ctx, 'workers-pop'),
    };
  };

  /** 일 보기에서는 그날 시공한 사람만 남긴다(12-27 사장님 "해당일 시공 없는 시공기사들은 제외"). 그날 품목을 모두 뺀 사람은 되돌릴 수 있게 남긴다. */
  P.workedPeople = function (ctx, list) {
    var st = ctx.state;
    if (st.mode !== 'day') return list;
    return list.filter(function (p) { return !!(p.days || []).length || (p.cleared || []).some(function (c) { return c.day === st.day; }); });
  };

  P.filters = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
