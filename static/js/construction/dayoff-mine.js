/* 시공팀 휴무 — 내 휴무 목록 · 서랍 "대기 n" · 시공 첫 화면 주 달력 "휴무" · 들어오는 길.
   시안 docs/specs/2026-12-17-installer-dayoff_mockup.html 200줄(서랍 칸) · 219줄(주 달력 휴무) · 270~283줄(내 휴무).
   자료 · 요청 · 알림 띠는 dayoff-sheet.js 의 window.FomsDayoff 를 같이 쓴다(이 파일보다 먼저 실린다). */
(function () {
  'use strict';
  if (window.__FOMS_DAYOFF_MINE_BOUND) return;
  window.__FOMS_DAYOFF_MINE_BOUND = true;

  var D = window.FomsDayoff = window.FomsDayoff || {};
  var BADGE = { APPROVED: ['fdo-b-ok', '받음'], WAITING: ['fdo-b-wait', '기다림'], REJECTED: ['fdo-b-no', '안 됨'],
    CANCELED: ['fdo-b-cancel', '출고에서 취소'] };

  // 서버가 한국 시각 "YYYY-MM-DD HH:MM" 으로 준다 — 월-일만 자른다.
  function kstMd(s) { return s ? String(s).slice(5, 10) : ''; }

  // 한 줄 = 날짜 하나(시안 274~275줄 — 같은 신청의 두 날도 줄을 나눈다). 설정에서 바로 넣은 휴무는 날짜 · 받음만.
  function entries(data) {
    var out = [];
    var covered = {};
    (data.requests || []).forEach(function (r) {
      if (r.status === 'CANCELED' || !BADGE[r.status]) return; // 취소는 아래에서 따로
      (r.dates || []).forEach(function (d) {
        out.push({ date: d, status: r.status, req: r });
        if (r.status === 'APPROVED') covered[d] = true;
      });
    });
    (data.off_dates || []).forEach(function (d) {
      if (!covered[d]) out.push({ date: d, status: 'APPROVED', req: null });
    });
    // 출고에서 뺀 날은 남겨 보인다. 그 뒤 다시 신청했거나 다시 쉬게 된 날은 새 줄만 보인다.
    var shown = {};
    out.forEach(function (e) { shown[e.date] = true; });
    (data.requests || []).forEach(function (r) {
      if (!r.canceled_by_shipment) return;
      (r.dates || []).forEach(function (d) {
        if (shown[d]) return;
        shown[d] = true;
        out.push({ date: d, status: 'CANCELED', req: r });
      });
    });
    return out;
  }

  function rowHtml(e) {
    var r = e.req;
    var small = '';
    if (r && r.status === 'REJECTED' && r.reject_reason) small = '출고 담당: ' + r.reject_reason;
    else if (r && r.status === 'CANCELED') small = '출고 담당이 ' + kstMd(r.decided_at) + '에 취소했습니다';
    else if (r) small = kstMd(r.created_at) + ' 신청' + (r.memo ? ' · ' + r.memo : '');
    var b = BADGE[e.status];
    return '<div class="fdo-row"><div class="fdo-dt">' + D.md(e.date) + '(' + D.wd(e.date) + ')'
      + (small ? '<small>' + D.esc(small) + '</small>' : '') + '</div>'
      + '<span class="fdo-badge ' + b[0] + '">' + b[1] + '</span>'
      + (D.canCancel(r, e.date) ? '<button type="button" class="fdo-pill" data-fdo-cancel="' + D.esc(r.id) + '">취소</button>' : '')
      + '</div>';
  }

  function listHtml(data) {
    var all = entries(data);
    if (!all.length) return '<div class="fdo-empty">아직 신청한 휴무가 없습니다.</div>';
    var nowYm = String(data.today || '').slice(0, 7);
    var groups = {};
    all.forEach(function (e) { (groups[e.date.slice(0, 7)] = groups[e.date.slice(0, 7)] || []).push(e); });
    return Object.keys(groups).sort().reverse().map(function (ym) {
      var list = groups[ym].sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
      if (nowYm && ym < nowYm) list.reverse(); // 지난 달은 최근 날부터(시안 279~280줄)
      return '<div class="fdo-sec">' + (+ym.slice(5, 7)) + '월</div><div class="fdo-card fdo-card--rows">'
        + list.map(rowHtml).join('') + '</div>';
    }).join('');
  }

  function renderMine() {
    var main = document.querySelector('[data-fdo-layer="mine"] [data-fdo-main]');
    if (!main) return;
    if (!D.data) {
      main.innerHTML = '<div class="fdo-warn" role="alert">' + D.esc(D.error || '휴무 정보를 불러오지 못했습니다.') + '</div>';
      return;
    }
    main.innerHTML = listHtml(D.data) + '<button type="button" class="fdo-btn fdo-btn--mt" data-fdo-new>＋ 휴무 신청하기</button>';
  }

  D.openMine = async function () {
    if (D.closeLayers) D.closeLayers();
    var host = document.createElement('div');
    host.className = 'fdo-layer';
    host.setAttribute('data-fdo-layer', 'mine');
    host.innerHTML = '<div class="fdo-page" role="dialog" aria-modal="true" aria-label="내 휴무">'
      + '<div class="fdo-hdr"><button type="button" class="fdo-ic" data-fdo-back aria-label="뒤로">‹</button>'
      + '<span class="fdo-t">내 휴무</span><span class="fdo-ic"></span></div>'
      + '<div class="fdo-body" data-fdo-main><div class="fdo-empty">불러오는 중입니다.</div></div></div>';
    document.body.appendChild(host);
    if (D.load) await D.load();
    renderMine();
  };

  async function onCancel(btn) {
    if (btn.disabled) return;
    var id = btn.getAttribute('data-fdo-cancel');
    var req = ((D.data && D.data.requests) || []).filter(function (r) { return String(r.id) === String(id); })[0]
      || { id: id, status: 'WAITING', dates: [] }; // 그새 사라진 신청 — 서버가 까닭을 알려 준다
    btn.disabled = true;
    var done = await D.cancel(req);
    btn.disabled = false;
    if (!done) return;
    renderMine();
  }

  // ---- 서랍 "대기 n" · 주 달력 "휴무" ----
  function paintMarks() {
    var data = D.data;
    var waiting = data ? (data.requests || []).filter(function (r) { return r.status === 'WAITING'; }).length : 0;
    document.querySelectorAll('[data-foms-dayoff-wait]').forEach(function (b) {
      b.textContent = '대기 ' + waiting;
      b.hidden = !waiting;
    });
    var off = (data && data.off_dates) || [];
    document.querySelectorAll('.fld-week__day[data-date]').forEach(function (day) {
      var isOff = off.indexOf(day.getAttribute('data-date')) >= 0;
      var tag = day.querySelector('.fld-week__offtag');
      day.classList.toggle('fld-week__day--off', isOff);
      if (isOff && !tag) {
        tag = document.createElement('span');
        tag.className = 'fld-week__offtag';
        tag.textContent = '휴무';
        day.appendChild(tag);
      } else if (!isOff && tag) {
        tag.remove();
      }
    });
  }
  if (D.on) D.on(paintMarks);

  var lastLoad = 0;
  function refresh() {
    if (!document.querySelector('[data-foms-dayoff-open]') || !D.load) return;
    if (Date.now() - lastLoad < 60000) { paintMarks(); return; }
    lastLoad = Date.now();
    D.load();
  }

  function openFromUrl() {
    var url;
    try { url = new URL(window.location.href); } catch (e) { return; }
    var want = url.searchParams.get('dayoff');
    if (!want || !document.querySelector('[data-foms-dayoff-open]')) return;
    url.searchParams.delete('dayoff');
    try { window.history.replaceState(window.history.state, '', url.toString()); } catch (e) { /* 주소를 못 고쳐도 창은 연다 */ }
    if (want === 'mine') D.openMine(); else if (D.openSheet) D.openSheet();
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    var open = t.closest('[data-foms-dayoff-open]');
    if (open) {
      ev.preventDefault();
      var drawer = document.getElementById('erp-mobile-menu-drawer');
      var oc = drawer && window.bootstrap && window.bootstrap.Offcanvas ? window.bootstrap.Offcanvas.getInstance(drawer) : null;
      if (oc) oc.hide();
      if (D.openSheet) D.openSheet();
      return;
    }
    if (!t.closest('[data-fdo-layer="mine"]')) return;
    var cancel = t.closest('[data-fdo-cancel]');
    if (cancel) { onCancel(cancel); return; }
    if (t.closest('[data-fdo-new]')) { D.closeLayers(); if (D.openSheet) D.openSheet(); return; }
    if (t.closest('[data-fdo-back]')) D.closeLayers();
  });

  ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'].forEach(function (name) {
    document.addEventListener(name, function () { refresh(); paintMarks(); });
  });
  window.addEventListener('pageshow', paintMarks);

  function boot() { refresh(); openFromUrl(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
