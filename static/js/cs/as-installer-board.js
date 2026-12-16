/**
 * AS 담당 기사님 폰 AS 탭 — 목록(시안 docs/design/mockups/mobile-as-installer-tab.html 10판 376~567행 · 동작 943~1000행).
 * 날짜별(일주일 달력, 고른 날만) · 지역별(칩으로 거르기), [진행 중 | 끝낸 AS], 달력 좌우로 밀어 주 바꾸기.
 * 값: 첫 화면은 data-asi-board(서버가 넣은 /api/as/installer-board 값), 그 뒤는 같은 API 를 다시 읽는다.
 * 상세 열기는 as-installer-detail.js(ns.openDetail), 판정 창은 as-installer-verdict.js.
 */
(function () {
  'use strict';
  var ns = window.FomsAsInstaller = window.FomsAsInstaller || {};
  var WD = ['일', '월', '화', '수', '목', '금', '토'];

  function safeJsonParse(text, fallback) {
    try { return text ? JSON.parse(text) : fallback; } catch (e) { return fallback; }
  }
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toDate(iso) { var p = String(iso || '').split('-'); return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])); }
  function addDays(iso, n) { var d = toDate(iso); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
  function md(iso) { return iso ? iso.slice(5, 7) + '/' + iso.slice(8, 10) : ''; }
  function dayHead(iso) { var d = toDate(iso); return (d.getUTCMonth() + 1) + '월 ' + d.getUTCDate() + '일 (' + WD[d.getUTCDay()] + ')'; }
  ns.esc = esc;
  ns.safeJsonParse = safeJsonParse;

  function rootEl() { return document.querySelector('[data-asi-root]'); }
  function st(root) { return root && root._asi; }
  function isLate(row, today) { return !!row.visit_date && row.visit_date < today && !row.completed_date; }

  function rowHtml(row, s, mode) {
    var today = s.board.today || '';
    var mt, cls = 'mt';
    if (mode === 'region') {
      if (!row.visit_date) { mt = '미정'; cls += ' nd'; }
      else if (row.visit_date === today) { mt = '오늘'; }
      else { mt = md(row.visit_date); if (isLate(row, today)) cls += ' late'; }
    } else {
      mt = row.visit_time || (row.visit_date ? '-' : '미정');
      if (!row.visit_date) cls += ' nd';
    }
    var round = Number(row.round) || 1;
    var place = [row.region, row.dong].filter(Boolean).join(' ');
    var line2 = [place, row.summary].filter(Boolean).join(' · ');
    var who = row.is_mine ? '<span class="mw me">나</span>'
      : (row.worker_name ? '<span class="mw">' + esc(row.worker_name) + '</span>' : '<span class="mw none">기사 미정</span>');
    return '<button type="button" class="asi-mrow" data-asi-open="' + esc(row.order_id) + '">' +
      '<span class="' + cls + '">' + esc(mt) + '</span><div class="mb"><div class="m1">' + esc(row.customer_name || '이름 없음') +
      (round >= 2 ? '<i>' + round + '회차</i>' : '') + '</div><div class="m2">' + esc(line2) + '</div></div>' + who + '</button>';
  }

  function groupHtml(head, rows, s, mode) {
    if (!rows.length) return '';
    return head.replace('{n}', rows.length + '건') + '<div class="asi-mlist">' +
      rows.map(function (r) { return rowHtml(r, s, mode); }).join('') + '</div>';
  }
  function dayHeadHtml(iso, today, rows) {
    var late = iso < today && rows.some(function (r) { return !r.completed_date; });
    var label = dayHead(iso) + (iso === today ? ' · 오늘' : (late ? ' · <i class="late">지남</i>' : ''));
    return '<div class="asi-mday' + (iso === today ? ' today' : '') + '"><div>' + label + '</div><span>{n}</span></div>';
  }
  function byTime(a, b) { return String(a.visit_time || '99').localeCompare(String(b.visit_time || '99')); }

  function renderWeek(root, s) {
    var b = s.board, today = b.today || '', start = b.week_start || today;
    var html = '';
    for (var i = 0; i < 7; i++) {
      var iso = addDays(start, i);
      var rows = (b.rows || []).filter(function (r) { return r.visit_date === iso; });
      var late = rows.some(function (r) { return isLate(r, today); });
      var cls = 'asi-wd' + (iso === s.day ? ' on' : '') + (late ? ' late' : '');
      html += '<button type="button" class="' + cls + '" data-asi-day="' + iso + '">' + WD[i] + '<b>' + toDate(iso).getUTCDate() +
        '</b><div class="asi-dots">' + (rows.length ? '<i></i>' : '') + '</div></button>';
    }
    root.querySelector('[data-asi-week]').innerHTML = html;
  }

  function renderDate(root, s) {
    var b = s.board, today = b.today || '', start = b.week_start || '';
    var rows = b.rows || [];
    var undated = rows.filter(function (r) { return !r.visit_date; });
    // 끝낸 AS 는 '지난 주 못 끝낸' 묶음이 맞지 않는다 — 날짜 미정 건만 안내하고, 없으면 줄을 숨긴다.
    var older = s.state === 'done' ? [] : rows.filter(function (r) { return r.visit_date && r.visit_date < start; });
    var bar = root.querySelector('[data-asi-nodate]');
    bar.hidden = !(undated.length || older.length);
    root.querySelector('[data-asi-nodate-text]').textContent = '날짜 미정 AS ' + undated.length + '건' +
      (older.length ? ' · 지난 주 못 끝낸 AS ' + older.length + '건' : '');
    var html = '';
    if (s.day === 'nodate') {
      html += groupHtml('<div class="asi-mday"><div>날짜 미정</div><span>{n}</span></div>', undated, s, 'date');
      var days = older.map(function (r) { return r.visit_date; }).filter(function (d, i, a) { return a.indexOf(d) === i; }).sort();
      days.forEach(function (d) {
        var dr = older.filter(function (r) { return r.visit_date === d; }).sort(byTime);
        html += groupHtml(dayHeadHtml(d, today, dr), dr, s, 'date');
      });
    } else {
      var dr = rows.filter(function (r) { return r.visit_date === s.day; }).sort(byTime);
      html = groupHtml(dayHeadHtml(s.day, today, dr), dr, s, 'date');
    }
    root.querySelector('[data-asi-days]').innerHTML = html;
    root.querySelector('[data-asi-day-empty]').hidden = !!html;
    renderWeek(root, s);
  }

  function renderRegion(root, s) {
    var b = s.board, rows = b.rows || [], regions = b.regions || [];
    var chips = '<button type="button" class="asi-rchip' + (s.region === 'all' ? ' on' : '') + '" data-asi-region="all">전체 <b>' + rows.length + '</b></button>';
    regions.forEach(function (g) {
      chips += '<button type="button" class="asi-rchip' + (s.region === g.name ? ' on' : '') + '" data-asi-region="' + esc(g.name) + '">' +
        esc(g.name) + ' <b>' + (Number(g.count) || 0) + '</b></button>';
    });
    root.querySelector('[data-asi-regions]').innerHTML = chips;
    var html = '';
    regions.forEach(function (g) {
      if (s.region !== 'all' && s.region !== g.name) return;
      var gr = rows.filter(function (r) { return (r.region || '그 밖') === g.name; }).sort(function (a, c) {
        return String(a.visit_date || '9999').localeCompare(String(c.visit_date || '9999')) || byTime(a, c);
      });
      html += groupHtml('<div class="asi-mday"><div>' + esc(g.name) + '</div><span>{n}</span></div>', gr, s, 'region');
    });
    root.querySelector('[data-asi-region-list]').innerHTML = html;
    root.querySelector('[data-asi-region-empty]').hidden = !!html;
  }

  function render(root) {
    var s = st(root);
    if (!s) return;
    root.querySelectorAll('[data-asi-view]').forEach(function (x) { x.classList.toggle('on', x.dataset.asiView === s.view); });
    root.querySelectorAll('[data-asi-panel]').forEach(function (p) { p.hidden = p.dataset.asiPanel !== s.view; });
    root.querySelectorAll('[data-asi-state]').forEach(function (x) { x.classList.toggle('on', x.dataset.asiState === s.state); });
    if (s.state === 'open') root.querySelector('[data-asi-open-count]').textContent = String((s.board.rows || []).length);
    renderDate(root, s);
    renderRegion(root, s);
  }

  function pickDay(b, prev) {
    var today = b.today || '', start = b.week_start || today, end = b.week_end || addDays(start, 6);
    if (prev && prev !== 'nodate' && prev >= start && prev <= end) return prev;
    if (today >= start && today <= end) return today;
    var first = (b.rows || []).map(function (r) { return r.visit_date; }).filter(function (d) { return d && d >= start && d <= end; }).sort()[0];
    return first || start;
  }

  async function load(root, week) {
    var s = st(root);
    var url = '/api/as/installer-board?view=date&state=' + encodeURIComponent(s.state) + (week ? '&week=' + encodeURIComponent(week) : '');
    try {
      var res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      var data = await res.json();
      if (!data || data.success !== true || !data.data) throw new Error((data && data.error) || '목록을 불러오지 못했습니다.');
      s.board = data.data;
      s.day = pickDay(s.board, s.day);
      if (s.region !== 'all' && !(s.board.regions || []).some(function (g) { return g.name === s.region; })) s.region = 'all';
      render(root);
    } catch (err) {
      if (typeof window.showToast === 'function') window.showToast('목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.', 'error');
    }
  }
  ns.reload = function () { var root = rootEl(); if (st(root)) return load(root, st(root).board.week_start); return null; };

  function init() {
    var root = rootEl();
    if (!root || root._asi) return;
    var board = safeJsonParse(root.getAttribute('data-asi-board'), null) || {};
    root._asi = { board: board, view: 'date', state: 'open', region: 'all', day: pickDay(board, null) };
    render(root);
    var week = root.querySelector('[data-asi-week]'), sx = null;
    week.addEventListener('pointerdown', function (e) { sx = e.clientX; week._swiped = false; });
    week.addEventListener('pointerup', function (e) {
      if (sx === null) return;
      var dx = e.clientX - sx; sx = null;
      if (Math.abs(dx) > 40) {
        // 밀기 뒤 click 이 오지 않는 기기도 있어 잠깐 뒤에 스스로 푼다(다음 날짜 누름을 먹지 않게).
        week._swiped = true; setTimeout(function () { week._swiped = false; }, 400);
        load(root, addDays(root._asi.board.week_start, dx < 0 ? 7 : -7));
      }
    });
  }

  document.addEventListener('click', function (e) {
    var root = rootEl(), s = st(root);
    if (!s || !root.contains(e.target)) return;
    var t = e.target.closest('[data-asi-day],[data-asi-view],[data-asi-state],[data-asi-region],[data-asi-nodate],[data-asi-open]');
    if (!t) return;
    if (t.hasAttribute('data-asi-open')) { if (ns.openDetail) ns.openDetail(t.getAttribute('data-asi-open')); return; }
    if (t.hasAttribute('data-asi-day')) {
      var week = root.querySelector('[data-asi-week]');
      if (week._swiped) { week._swiped = false; return; }
      s.day = t.dataset.asiDay;
    } else if (t.hasAttribute('data-asi-view')) { s.view = t.dataset.asiView; }
    else if (t.hasAttribute('data-asi-region')) { s.region = t.dataset.asiRegion; }
    else if (t.hasAttribute('data-asi-nodate')) { s.day = 'nodate'; }
    else if (t.hasAttribute('data-asi-state')) {
      if (s.state === t.dataset.asiState) return;
      s.state = t.dataset.asiState;
      render(root);
      load(root, s.board.week_start);
      return;
    }
    render(root);
    if (s.view === 'date') window.scrollTo(0, 0);
  });

  document.addEventListener('foms:main-content-swapped', init);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
