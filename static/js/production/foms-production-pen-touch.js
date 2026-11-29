/* 생산 도면 펜 기록 — 펜 닿음 문 · 손날 문 · 기기 진단 띠(사장님 2026-11-29 운영 태블릿: "화면에 닿지않아도 그려짐" · "손 날이 화면에 닿고도
 * 펜 필기가 가능해야돼"). 보기 JS 가 [기록 쓰기]를 처음 누를 때 pen-ink → 이 파일 → pen 차례로 받는다(첫 화면 값 0). 약속: 펜으로만 쓴다 ·
 * 손가락은 도면을 움직이고 키운다(14번 답 "펜으로만").
 * ① 닿음 문(pen-ink.js down · move 맨 앞이 부른다): 펜 끝이 닿아 있을 때만 선이 는다. 닿음 = buttons & 1(펜 끝 · 마우스 왼쪽) 그리고 펜이면
 *   필압 > 0 — 필압을 한 번이라도 준 펜만 본다(필압 없는 기기는 늘 0 을 줄 수 있어 단추만 본다). 쓰는 중 닿음이 끊긴 사건(떠서 온 pointermove)이
 *   오면 그 자리에서 선을 끝낸다(pointerup 을 놓쳐도 — 크롬은 뜬 펜에도 같은 pointerId 로 pointermove 를 준다). 끝난 뒤 pointerdown 없이 다시 닿으면
 *   새 선(늦은 닿음 · 첫 표본 필압 0 도 같은 길). 옆 단추(buttons 2)는 지금처럼(닿은 채 누르면 계속 쓴다, 뜬 채 누르면 아무 일 없음) ·
 *   뒤집은 지우개 끝(button 5 · buttons 32)은 지금처럼 쓰지 않는다.
 * ② 손날 문(parts-zoom.js usable 이 touch 사건마다 부른다): 쓰는 화면에서 손 사건 묶음(첫 손이 닿을 때 ~ 다 뗄 때)을 손짓으로 받지 않는 때 —
 *   펜이 쓰는 중 · 펜 사건(뜸 포함)이 NEAR_MS 안에 왔음 · 닿은 반지름이 PALM_R 넘음(손바닥 · 손날). 묶음 중에 하나라도 걸리면 다 뗄 때까지 안 받는다
 *   (펜을 뗀 사이 손날이 움직여도 그림이 안 끌린다). 펜이 멀어진 뒤 손가락 끌기 · 두 손가락 키우기는 지금처럼. 보기 화면(쓰기 아님)은 그대로.
 * ③ 진단 띠(주소에 ?pendebug=1): 쓰기 화면에서만 마지막 사건 줄 · 세는 수를 크게 보인다(사진 한 장으로 읽게). 서버로 아무것도 안 보낸다.
 * 판정은 리스너 차례에 기대지 않는다 — 문 함수가 사건마다 바로 판정하고, 띠는 그 사건의 판정을 따라 적는다. */
(function () {
  'use strict';
  if (window.FomsPenTouch) { return; }

  var NEAR_MS = 600; // 펜 사건(뜸 포함)이 마지막으로 온 뒤 이 시간 안에 닿은 손은 손짓이 아니다(손날 · 새끼손가락)
  var PALM_R = 40; // 닿은 반지름(보이는 px, Touch.radiusX/Y) — 넘으면 손바닥 · 손날(손끝은 10 ~ 25px)
  var ROWS = 8;
  var DEBUG = /[?&]pendebug=1(?:&|$)/.test(String((window.location && window.location.search) || ''));
  var s = { penAt: 0, sawPressure: false, pending: null, bad: false, why: '', verdict: null };
  var n = { penOn: 0, penHover: 0, touchOk: 0, touchDrop: 0, cancel: 0, lost: 0 };
  var rows = [];
  var strip = null;

  function now() { return Date.now(); }
  function pen() { return window.FomsPen || null; }
  function editing() { var p = pen(); return !!(p && p.editing && p.editing()); }
  function inking() { var p = pen(); return !!(p && p.inking && p.inking()); }
  function num(v) { return typeof v === 'number' && !isNaN(v); }
  function contact(e) {
    if (!e || e.pointerType === 'touch') { return false; }
    if (num(e.buttons) && !(e.buttons & 1)) { return false; }
    if (e.pointerType !== 'pen' || !num(e.pressure)) { return true; }
    if (e.pressure > 0 && num(e.buttons)) { s.sawPressure = true; }
    return e.pressure > 0 || !s.sawPressure;
  }
  function verdict(e, why) { // 이 사건의 판정(버린 까닭) — 띠가 이미 줄을 만들었으면 그 줄에 적는다
    s.verdict = { ev: e, why: why };
    var last = rows[rows.length - 1];
    if (last && last.ev === e) { last.why = why; render(); }
  }

  // ── ① 닿음 문 — 'ok' 면 지금처럼, 아니면 pen-ink.js 가 그 사건을 버린다 ──
  function down(e) {
    if (contact(e)) { s.pending = null; return 'ok'; }
    s.pending = e.pointerId; // 늦게 닿으면(pointerdown 없이) 새 선
    verdict(e, '안 닿음 — 안 씀');
    return 'no';
  }
  // a = 쓰는 중인 선(없으면 null). 'end' = 닿음이 끊겼다 — 선을 끝낸다 · 'start' = pointerdown 없이 다시 닿았다 — 새 선
  function move(e, a) {
    if (!e || e.pointerType === 'touch') { return 'ok'; }
    var on = contact(e);
    if (a && a.id === e.pointerId) {
      if (on) { return 'ok'; }
      s.pending = e.pointerId;
      verdict(e, '떨어짐 — 선 끝');
      return 'end';
    }
    if (!a && on && s.pending === e.pointerId) { s.pending = null; verdict(e, '다시 닿음 — 새 선'); return 'start'; }
    return 'ok';
  }

  // ── ② 손날 문 — true 면 확대 파일이 그 touch 사건을 손짓으로 받지 않는다(쓰는 화면만) ──
  function wide(list) {
    for (var i = 0; list && i < list.length; i += 1) {
      if (Math.max(Number(list[i].radiusX) || 0, Number(list[i].radiusY) || 0) > PALM_R) { return true; }
    }
    return false;
  }
  function refuse(e) {
    if (!e || typeof e.type !== 'string' || e.type.indexOf('touch') !== 0) { return false; }
    var all = e.touches ? e.touches.length : 0;
    var fresh = e.changedTouches ? e.changedTouches.length : 0;
    if (e.type === 'touchstart' && all <= fresh) { s.bad = false; } // 첫 손 = 새 묶음(끝을 못 봤어도 여기서 푼다)
    if (!editing()) { s.bad = false; return false; }
    if (!s.bad) {
      s.why = inking() ? '펜 쓰는 중' : wide(e.changedTouches) || wide(e.touches) ? '손바닥(넓음)' : now() - s.penAt < NEAR_MS ? '펜 가까움' : '';
      s.bad = !!s.why;
    }
    var bad = s.bad;
    if (e.type === 'touchstart') { n[bad ? 'touchDrop' : 'touchOk'] += fresh || 1; }
    verdict(e, bad ? '버림 ' + s.why : '받음');
    if ((e.type === 'touchend' || e.type === 'touchcancel') && all === 0) { s.bad = false; }
    return bad;
  }

  // ── 문서 리스너 — 펜이 가까움(뜸 포함) · 늦은 닿음 풀기 · 세는 수 · 진단 줄 ──
  function onPointer(e) {
    if (!e || !e.pointerType) { return; }
    if (e.pointerType === 'pen') { s.penAt = now(); }
    if ((e.type === 'pointerup' || e.type === 'pointercancel') && s.pending === e.pointerId) { s.pending = null; }
    if (!editing()) { return; }
    if (e.type === 'pointercancel' && e.pointerType !== 'touch') { n.cancel += 1; } // 펜 · 마우스 줄이 끊김(손 pointer 는 touch 줄로 본다)
    if (e.type === 'lostpointercapture' && e.pointerType !== 'touch' && inking()) { n.lost += 1; } // 쓰는 중 잡기 풀림만(뗀 뒤 풀림은 늘 온다)
    if (e.pointerType === 'pen' && (e.type === 'pointerdown' || e.type === 'pointermove')) { n[contact(e) ? 'penOn' : 'penHover'] += 1; }
    if (e.pointerType !== 'touch' || e.type !== 'pointermove') { note(e); }
  }
  function onTouch(e) { if (editing()) { note(e); } }
  function onMenu(e) { // 쓰는 화면에서 손바닥을 오래 대도 길게 누르기 메뉴 · 글 고르기가 펜 줄을 끊지 않게
    var t = e && e.target;
    if (editing() && t && typeof t.closest === 'function' && t.closest('[data-pp-viewer]') && e.preventDefault) { e.preventDefault(); }
  }

  // ── ③ 진단 띠 ──
  function f2(v) { return num(v) ? v.toFixed(2) : '-'; }
  function size(a, b) { return (num(a) ? Math.round(a) : '-') + '×' + (num(b) ? Math.round(b) : '-'); }
  function line(e) {
    if (e.type.indexOf('touch') === 0) {
      var t = (e.changedTouches && e.changedTouches[0]) || {};
      return e.type + ' 손 ' + (e.touches ? e.touches.length : 0) + ' r' + size(t.radiusX, t.radiusY) + ' id' + (num(t.identifier) ? t.identifier : '-');
    }
    return e.type + ' ' + e.pointerType + ' b' + (num(e.buttons) ? e.buttons : '-') + ' p' + f2(e.pressure) + ' ' + size(e.width, e.height) +
      ' id' + e.pointerId + ' ' + (contact(e) ? '닿음' : '안 닿음');
  }
  function note(e) { // 같은 꼴(종류 · 닿음 · 까닭)이 잇따르면 한 줄 ×N(뜬 펜 사건이 줄을 밀어내지 않게)
    if (!DEBUG) { return; }
    var text = line(e);
    var why = s.verdict && s.verdict.ev === e ? s.verdict.why : '';
    var key = text.replace(/ (p|r)\S+| [-\d]+×\S+| id\S+| 손 \d+/g, '') + '|' + why;
    var last = rows[rows.length - 1];
    if (last && last.key === key) {
      last.times += 1; last.ev = e; last.text = text;
    } else {
      rows.push({ ev: e, key: key, text: text, why: why, times: 1 });
      if (rows.length > ROWS) { rows.shift(); }
    }
    render();
  }
  function head() {
    var nav = window.navigator || {};
    var mm = function (q) { try { return window.matchMedia && window.matchMedia(q).matches ? 'Y' : 'n'; } catch (err) { return '?'; } };
    return '[펜 진단] 손점 ' + (nav.maxTouchPoints || 0) + ' · hover ' + mm('(any-hover: hover)') + ' · fine ' + mm('(any-pointer: fine)') +
      ' · raw ' + ('onpointerrawupdate' in window ? 'Y' : 'n') + ' · dpr ' + (window.devicePixelRatio || 1);
  }
  function render() {
    if (!DEBUG || !strip) { return; }
    var count = '펜 닿음 ' + n.penOn + ' · 펜 뜸 ' + n.penHover + ' · 손 받음 ' + n.touchOk + ' · 버림 ' + n.touchDrop + ' · 끊김 ' + n.cancel + ' · 잡기 풀림 ' + n.lost;
    strip.textContent = [head(), count].concat(rows.map(function (r) { return r.text + (r.times > 1 ? ' ×' + r.times : '') + (r.why ? ' — ' + r.why : ''); })).join('\n');
  }
  function sync() { // 쓰기 화면일 때만 보인다
    if (!DEBUG) { return; }
    if (!strip && document.body) {
      strip = document.createElement('div');
      strip.className = 'pp-pendbg';
      strip.setAttribute('data-pp-pendbg', '');
      strip.setAttribute('aria-hidden', 'true');
      document.body.appendChild(strip);
    }
    if (!strip) { return; }
    strip.hidden = !editing();
    render();
  }

  if (typeof document.addEventListener === 'function') {
    ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (k) { document.addEventListener(k, onPointer, true); });
    if (DEBUG) { ['touchstart', 'touchmove', 'touchend', 'touchcancel'].forEach(function (k) { document.addEventListener(k, onTouch, { capture: true, passive: true }); }); }
    document.addEventListener('contextmenu', onMenu, true);
  }
  if (DEBUG && typeof window.setInterval === 'function') { window.setInterval(sync, 400); sync(); }

  window.FomsPenTouch = { down: down, move: move, refuse: refuse, contact: contact, NEAR_MS: NEAR_MS, PALM_R: PALM_R };
})();
