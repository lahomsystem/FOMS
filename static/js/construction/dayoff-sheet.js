/* 시공팀 휴무 신청 창(기사님 폰).
   시안 docs/specs/2026-12-17-installer-dayoff_mockup.html 422~441줄(창 모양) · 451~489줄(동작)을 그대로 옮겼다.
   - 7일 안(min_date 앞)은 회색, 못 고른다. 칸 우선순위 = 못 고름 > 받은 휴무 > 기다림 > 고름 > 시공 잡힘(시안 464~468줄).
   - 받은 휴무 · 기다림 칸을 누르면 취소할지 묻는다(사장님 12-29). 고른 날이 없으면 "휴무 신청하기"도 아무 일 없다.
   - 공용 자료 · 요청 · 알림 띠는 window.FomsDayoff 에 둔다(내 휴무 목록 · 서랍 숫자 · 주 달력 "휴무"는 dayoff-mine.js). */
(function () {
  'use strict';
  if (window.__FOMS_DAYOFF_SHEET_BOUND) return;
  window.__FOMS_DAYOFF_SHEET_BOUND = true;

  var API = '/api/construction/dayoff';
  var WD = ['일', '월', '화', '수', '목', '금', '토'];
  var LOAD_FAIL = '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.';
  var D = window.FomsDayoff = window.FomsDayoff || {};
  var listeners = [];
  D.data = null;
  D.error = '';

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function iso(y, m, d) { return y + '-' + pad(m) + '-' + pad(d); }
  D.esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  };
  D.md = function (s) { return (+s.slice(5, 7)) + '월 ' + (+s.slice(8, 10)) + '일'; };
  D.wd = function (s) { return WD[new Date(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)).getDay()]; };
  D.on = function (fn) { listeners.push(fn); };
  D.emit = function () { listeners.forEach(function (fn) { try { fn(D.data); } catch (e) { /* 한 칸이 깨져도 나머지는 칠한다 */ } }); };

  D.load = async function () {
    try {
      var res = await fetch(API, { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' } });
      var body = await res.json();
      if (body && body.success) { D.data = body.data || {}; D.error = ''; }
      else { D.data = null; D.error = (body && body.error) || LOAD_FAIL; }
    } catch (e) {
      D.data = null;
      D.error = LOAD_FAIL;
    }
    D.emit();
    return D.data;
  };

  D.post = async function (url, payload) {
    try {
      var send = window.fomsWriteFetch || fetch;
      var res = await send(url, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
        body: JSON.stringify(payload || {})
      });
      var body = await res.json();
      if (body && body.success) return body;
      return { success: false, error: (body && body.error) || '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.' };
    } catch (e) {
      return { success: false, error: '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.' };
    }
  };

  D.toast = function (msg, ms) {
    var old = document.querySelector('[data-fdo-toast]');
    if (old) old.remove();
    var host = document.createElement('div');
    host.className = 'fdo-layer';
    host.setAttribute('data-fdo-toast', '');
    host.innerHTML = '<div class="fdo-toast" role="status">' + D.esc(msg) + '</div>';
    document.body.appendChild(host);
    setTimeout(function () { host.remove(); }, ms || 2200);
  };

  D.closeLayers = function () {
    document.querySelectorAll('[data-fdo-layer]').forEach(function (el) { el.remove(); });
  };

  D.waitDates = function (data) {
    var out = [];
    ((data && data.requests) || []).forEach(function (r) {
      if (r.status === 'WAITING') out = out.concat(r.dates || []);
    });
    return out;
  };

  // 취소할 수 있는 신청 = 기다리는 신청 전부 + 받은 휴무 가운데 오늘부터의 날(지난 휴무는 남는다).
  D.canCancel = function (req, date) {
    return !!req && (req.status === 'WAITING' || (req.status === 'APPROVED' && date >= ((D.data && D.data.today) || '')));
  };
  D.requestOn = function (date) {
    return ((D.data && D.data.requests) || []).filter(function (r) {
      return D.canCancel(r, date) && (r.dates || []).indexOf(date) >= 0;
    })[0] || null;
  };
  // 한 신청에 날이 여럿이면 다 같이 취소된다 — 누르기 전에 날짜를 보여 주고 묻는다(사장님 12-17).
  D.cancel = async function (req) {
    var approved = req.status === 'APPROVED';
    var days = (req.dates || []).filter(function (d) { return D.canCancel(req, d); });
    var what = days.map(D.md).join(', ') || '이 날';
    var msg = days.length > 1 ? '같이 신청한 ' + what + '이 모두 취소됩니다. 취소할까요?'
      : what + (approved ? ' 휴무를 취소할까요?' : ' 휴무 신청을 취소할까요?');
    if (approved) msg += '\n출고 일정에서도 휴무가 빠집니다.';
    if (!window.confirm(msg)) return false;
    var res = await D.post(API + '/' + encodeURIComponent(req.id) + '/cancel', {});
    if (!res.success) { D.toast(res.error, 4000); return false; }
    D.toast(approved ? '휴무를 취소했습니다.' : '휴무 신청을 취소했습니다.');
    await D.load();
    return true;
  };

  // 한 달 휴무 수 = 받음 + 기다림(+ 이번에 고른 날). 서버 month_counts 가 있으면 그 값을 쓴다.
  D.monthCount = function (data, ym) {
    var mc = (data && data.month_counts && data.month_counts[ym]) || null;
    var inMonth = function (list) { return list.filter(function (d) { return d.slice(0, 7) === ym; }).length; };
    return {
      approved: mc && mc.approved != null ? +mc.approved : inMonth((data && data.off_dates) || []),
      waiting: mc && mc.waiting != null ? +mc.waiting : inMonth(D.waitDates(data))
    };
  };

  var picks = [];
  var view = { y: 0, m: 0 };
  var bounds = { lo: 0, hi: 0 };

  function sheetEl() { return document.querySelector('[data-fdo-layer="sheet"]'); }
  function ymKey(y, m) { return y * 12 + (m - 1); }

  function mainHtml() {
    return '<div class="fdo-mhead"><button type="button" data-fdo-mon="-1" aria-label="지난달">‹</button>'
      + '<span data-fdo-mtitle></span><button type="button" data-fdo-mon="1" aria-label="다음 달">›</button></div>'
      + '<div class="fdo-cal" data-fdo-cal></div>'
      + '<div class="fdo-legend"><span><i class="fdo-sw-lock"></i>7일 안이라 못 고름</span><span><i class="fdo-sw-done"></i>받은 휴무</span>'
      + '<span><i class="fdo-sw-wait"></i>기다림</span><span class="fdo-lg-work">· 시공 잡힘</span></div>'
      + '<div class="fdo-sum" data-fdo-sum></div>'
      + '<div class="fdo-warn" data-fdo-warn hidden>이번 달 휴무가 4번이 됩니다. 물량 배정에 불리하실 수 있습니다.</div>'
      + '<input class="fdo-memo" type="text" maxlength="200" data-fdo-memo placeholder="하실 말씀(안 적어도 됩니다)" aria-label="하실 말씀">'
      + '<div class="fdo-spacer"></div>'
      + '<button type="button" class="fdo-btn" data-fdo-go>휴무 신청하기</button>';
  }

  function renderMain() {
    var el = sheetEl();
    if (!el) return;
    var main = el.querySelector('[data-fdo-main]');
    if (!D.data) {
      main.innerHTML = '<div class="fdo-warn" role="alert">' + D.esc(D.error || LOAD_FAIL) + '</div>';
      return;
    }
    var today = D.data.today || iso(new Date().getFullYear(), new Date().getMonth() + 1, new Date().getDate());
    var minD = D.data.min_date || today;
    bounds.lo = ymKey(+today.slice(0, 4), +today.slice(5, 7));
    bounds.hi = bounds.lo + 6;
    if (!view.y) {
      var start = Math.min(Math.max(bounds.lo, ymKey(+minD.slice(0, 4), +minD.slice(5, 7))), bounds.hi);
      // 이번 달 남은 날이 모두 7일 안이면 고를 수 있는 첫 달부터 보여 준다.
      var lastOfThis = iso(+today.slice(0, 4), +today.slice(5, 7), new Date(+today.slice(0, 4), +today.slice(5, 7), 0).getDate());
      if (minD <= lastOfThis) start = bounds.lo;
      view.y = Math.floor(start / 12);
      view.m = (start % 12) + 1;
    }
    main.innerHTML = mainHtml();
    paint();
  }

  function paint() {
    var el = sheetEl();
    if (!el || !D.data) return;
    var cal = el.querySelector('[data-fdo-cal]');
    if (!cal) return;
    var minD = D.data.min_date || D.data.today || '';
    var off = D.data.off_dates || [];
    var wait = D.waitDates(D.data);
    var work = D.data.work_dates || [];
    var ym = view.y + '-' + pad(view.m);
    var first = new Date(view.y, view.m - 1, 1).getDay();
    var last = new Date(view.y, view.m, 0).getDate();
    var html = WD.map(function (w) { return '<div class="fdo-w">' + w + '</div>'; }).join('');
    for (var b = 0; b < first; b++) html += '<div class="fdo-c is-blank" aria-hidden="true"></div>';
    for (var d = 1; d <= last; d++) {
      var key = iso(view.y, view.m, d);
      var cls = '';
      var tag = '';
      // 받은 휴무 · 기다림은 7일 안으로 들어와도 그대로 보인다(누를 수 없는 건 같다).
      if (off.indexOf(key) >= 0) { cls = 'is-done'; tag = '휴무'; }
      else if (wait.indexOf(key) >= 0) { cls = 'is-wait'; tag = '기다림'; }
      else if (key < minD) cls = 'is-lock';
      else if (picks.indexOf(key) >= 0) { cls = 'is-pick'; tag = '고름'; }
      else if (work.indexOf(key) >= 0) { cls = 'is-work'; tag = '시공'; }
      html += '<button type="button" class="fdo-c ' + cls + '" data-fdo-d="' + key + '"'
        + (cls === 'is-lock' ? ' aria-disabled="true"' : '') + ' aria-label="' + D.md(key) + (tag ? ' ' + tag : '') + '">'
        + d + (tag ? '<small>' + tag + '</small>' : '') + '</button>';
    }
    cal.innerHTML = html;
    el.querySelector('[data-fdo-mtitle]').textContent = view.y + '년 ' + view.m + '월';
    var cur = ymKey(view.y, view.m);
    el.querySelector('[data-fdo-mon="-1"]').disabled = cur <= bounds.lo;
    el.querySelector('[data-fdo-mon="1"]').disabled = cur >= bounds.hi;
    var cnt = D.monthCount(D.data, ym);
    var mine = picks.filter(function (p) { return p.slice(0, 7) === ym; }).length;
    var total = cnt.approved + cnt.waiting + mine;
    el.querySelector('[data-fdo-sum]').innerHTML = picks.length
      ? '고른 날 <b>' + picks.map(D.md).join(', ') + '</b><br>이번 달 휴무: 받은\u00a0휴무\u00a0' + cnt.approved + '번 + 아직\u00a0안\u00a0받은\u00a0신청\u00a0'
        + cnt.waiting + '번 + 이번\u00a0신청\u00a0' + mine + '번 = <b>' + total + '번</b>'
      : '쉴 날을 눌러 고르세요. 여러 날 골라도 됩니다.'
        + (off.concat(wait).some(D.requestOn) ? '<br>신청한 날을 누르면 취소할 수 있습니다.' : '');
    el.querySelector('[data-fdo-warn]').hidden = total < 4;
    // 합계 줄('이번 신청 2번')이 폰 너비 372~396px 에서 띄어쓰기 자리로 갈리지 않게 '+' · '=' 옆이 아닌 빈칸을 붙인다(12-18)
    var sumEl = el.querySelector('[data-fdo-sum]'), parts = sumEl.innerHTML.split('<br>');
    if (picks.length && parts[1]) sumEl.innerHTML = parts[0] + '<br>' + parts[1].replace(/([^+=]) (?=[^+=])/g, '$1\u00a0');
  }

  async function onTaken(btn, key) {
    var req = D.requestOn(key);
    if (!req) {
      if (key >= (D.data.today || '')) D.toast('출고 담당이 넣은 휴무입니다. 바꾸시려면 출고 담당에게 말씀해 주세요.', 4000);
      return;
    }
    btn.disabled = true;
    var done = await D.cancel(req);
    btn.disabled = false;
    if (!done) return;
    if (D.data) paint(); else renderMain();
  }

  function onCell(btn) {
    var c = btn.classList;
    if (c.contains('is-lock') || c.contains('is-blank')) return;
    var key = btn.getAttribute('data-fdo-d');
    if (c.contains('is-done') || c.contains('is-wait')) { onTaken(btn, key); return; }
    var k = picks.indexOf(key);
    if (k >= 0) picks.splice(k, 1); else picks.push(key);
    picks.sort();
    paint();
  }

  async function onGo(btn) {
    if (btn.disabled) return;
    if (!picks.length) { D.toast('쉴 날짜를 달력에서 먼저 골라 주세요.', 3000); return; } // 사장님 12-17
    var el = sheetEl();
    var memoEl = el && el.querySelector('[data-fdo-memo]');
    btn.disabled = true;
    var res = await D.post(API, { dates: picks.slice(), memo: memoEl ? memoEl.value.trim() : '' });
    if (!res.success) {
      btn.disabled = false;
      D.toast(res.error, 4000);
      return;
    }
    picks = [];
    D.toast('휴무를 신청했습니다. 출고 담당이 받아 주면 달력에 뜹니다.');
    await D.load();
    renderMain();
  }

  D.openSheet = async function () {
    D.closeLayers();
    picks = [];
    view = { y: 0, m: 0 };
    var host = document.createElement('div');
    host.className = 'fdo-layer';
    host.setAttribute('data-fdo-layer', 'sheet');
    host.innerHTML = '<div class="fdo-dim" data-fdo-close></div>'
      + '<div class="fdo-sheet" role="dialog" aria-modal="true" aria-label="휴무 신청">'
      + '<div class="fdo-grab"></div>'
      + '<p class="fdo-sh-t"><span>🌙 휴무 신청</span><button type="button" class="fdo-pill" data-fdo-mine>내 휴무 ›</button></p>'
      + '<div class="fdo-rules">*최소 7일전에 휴무신청을 해주셔야 합니다.<br>*월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다.</div>'
      + '<div data-fdo-main><div class="fdo-empty">불러오는 중입니다.</div></div></div>';
    document.body.appendChild(host);
    await D.load();
    renderMain();
  };

  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest || !t.closest('[data-fdo-layer="sheet"]')) return;
    var cell = t.closest('[data-fdo-d]');
    if (cell) { onCell(cell); return; }
    var mon = t.closest('[data-fdo-mon]');
    if (mon) {
      var next = ymKey(view.y, view.m) + (+mon.getAttribute('data-fdo-mon'));
      if (next < bounds.lo || next > bounds.hi) return;
      view.y = Math.floor(next / 12);
      view.m = (next % 12) + 1;
      paint();
      return;
    }
    var go = t.closest('[data-fdo-go]');
    if (go) { onGo(go); return; }
    if (t.closest('[data-fdo-mine]')) { D.closeLayers(); if (D.openMine) D.openMine(); return; }
    if (t.closest('[data-fdo-close]')) D.closeLayers();
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && document.querySelector('[data-fdo-layer]')) D.closeLayers();
  });
})();
