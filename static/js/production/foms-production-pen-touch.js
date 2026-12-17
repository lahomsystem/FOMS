/* 생산 도면 펜 기록 — 펜 닿음 문 · 손날 문 · 기기 진단 띠(사장님 2026-11-29 운영 태블릿: "화면에 닿지않아도 그려짐" · "손 날이 화면에 닿고도
 * 펜 필기가 가능해야돼"). 보기 JS 가 [기록 쓰기]를 처음 누를 때 pen-ink → 이 파일 → pen 차례로 받는다(첫 화면 값 0). 약속: 펜으로만 쓴다 ·
 * 손가락은 도면을 움직이고 키운다(14번 답 "펜으로만").
 * ① 닿음 문(pen-ink.js down · move 맨 앞이 부른다): 펜 끝이 닿아 있을 때만 선이 는다. 닿음 = buttons & 1(펜 끝 · 마우스 왼쪽) 그리고 펜이면
 *   필압이 문턱 이상 — 필압을 한 번이라도 준 펜만 본다(필압 없는 기기는 늘 0 을 줄 수 있어 단추만 본다). 문턱(11-29 공장 태블릿 진단 사진:
 *   펜이 화면에서 살짝 떠 있어도 buttons 1 · 필압 0.02 ~ 0.03 을 준다 — "펜 떨어진 상태에서도 그려져"): 새로 닿을 때 P_ON, 쓰는 중에는
 *   P_KEEP(살짝 약해져도 선이 안 끊기게). 필압 폭이 좁은 펜은 본 최대 필압의 P_PART 까지 문턱을 낮춘다(아예 안 써지는 일 없게). 쓰는 중 닿음이 끊긴 사건(떠서 온 pointermove)이
 *   오면 그 자리에서 선을 끝낸다(pointerup 을 놓쳐도 — 크롬은 뜬 펜에도 같은 pointerId 로 pointermove 를 준다). 끝난 뒤 pointerdown 없이 다시 닿으면
 *   새 선(늦은 닿음 · 첫 표본 필압 0 도 같은 길). 옆 단추(buttons 2)는 지금처럼(닿은 채 누르면 계속 쓴다, 뜬 채 누르면 아무 일 없음).
 *   지우개(2026-12-01 사장님 답 101 "지우개 단추 = 지우기로"): 펜의 지우개 단추 · 뒤집은 끝(W3C 표 button 5 · buttons 32 — 크롬은 안드로이드
 *   TOOL_TYPE_ERASER 를 pointerType pen · 닿은 동안 buttons 32 · down button 5 로 준다)도 닿음이다(같은 필압 문턱). 그 닿음 하나는 고른 도구와
 *   상관없이 지우개(rub — pen-ink.js down 이 닿는 순간 정한다, 떼면 원래 도구). 뜬 채 지우개 값(buttons 0 · 문턱 아래)은 아무 일 없음.
 * ② 손날 문(parts-zoom.js usable 이 touch 사건마다 부른다): 쓰는 화면에서 손 사건 묶음(첫 손이 닿을 때 ~ 다 뗄 때)을 손짓으로 받지 않는 때 —
 *   펜이 쓰는 중 · 펜 사건(뜸 포함)이 NEAR_MS 안에 왔음 · 닿은 반지름이 PALM_R 넘음(손바닥 · 손날). 묶음 중에 하나라도 걸리면 다 뗄 때까지 안 받는다
 *   (펜을 뗀 사이 손날이 움직여도 그림이 안 끌린다). 펜이 멀어진 뒤 손가락 끌기 · 두 손가락 키우기는 지금처럼. 보기 화면(쓰기 아님)은 그대로.
 * ③ 진단 띠(주소에 ?pendebug=1): 쓰기 화면에서만 마지막 사건 줄 · 세는 수를 크게 보인다(사진 한 장으로 읽게). 이 파일은 서버로 안 보낸다 —
 *   획 요약(12-10 사장님 "서버에서 실시간 확인" · "닿지도 않았는데 그려져" · "끝 부분에 달라 붙고")은 drain() 으로 내주고 pen.js 가 보낸다.
 *   획 하나 = 시작 · 끝 까닭 · 필압 폭 · 처음 4 · 마지막 8 표본(끝 기준 ms · 필압×1000 · 단추 · 끝 기준 px · 닿음) · 앞 획과의 틈 · 그 사이 뜬 채 눌린 사건 수.
 * 판정은 리스너 차례에 기대지 않는다 — 문 함수가 사건마다 바로 판정하고, 띠는 그 사건의 판정을 따라 적는다. */
(function () {
  'use strict';
  if (window.FomsPenTouch) { return; }

  var NEAR_MS = 600; // 펜 사건(뜸 포함)이 마지막으로 온 뒤 이 시간 안에 닿은 손은 손짓이 아니다(손날 · 새끼손가락)
  var PALM_R = 40; // 닿은 반지름(보이는 px, Touch.radiusX/Y) — 넘으면 손바닥 · 손날(손끝은 10 ~ 25px)
  var P_ON = 0.05; // 새 선을 시작하는 필압(뜬 펜 0.02 ~ 0.03 위) — 기기 사진으로 맞춘 값
  var P_KEEP = 0.035; // 쓰는 중 이어 가는 필압(이보다 약해지면 선 끝)
  var P_PART = 0.3; // 필압 폭이 좁은 펜 — 문턱은 본 최대 필압의 이 몫을 넘지 않는다
  var ROWS = 8;
  var DEBUG = /[?&]pendebug=1(?:&|$)/.test(String((window.location && window.location.search) || ''));
  // 획 요약 로그는 12-10 ~ 12-24(KST) 동안 주소 없이도 켠다(사장님 "주소 쓰기 힘들어") — 날짜가 지나면 저절로 꺼진다. 띠는 주소에서만.
  var LOG_FROM = 1796828400000, LOG_UNTIL = 1798038000000;
  var LOG = DEBUG || (Date.now() >= LOG_FROM && Date.now() < LOG_UNTIL);
  var s = { penAt: 0, sawPressure: false, maxP: 0, kept: 0, run: null, lastRun: null, pending: null, bad: false, why: '', verdict: null };
  var n = { penOn: 0, penHover: 0, touchOk: 0, touchDrop: 0, cancel: 0, lost: 0 };
  var rows = [];
  var log = { rec: null, ring: [], q: [], end: null, hv: 0 }; // 획 요약(LOG 일 때만)
  var KEY = 'foms_pen_maxp';
  try { var kept = parseFloat(window.localStorage.getItem(KEY)); if (kept > 0 && kept <= 1) { s.maxP = kept; s.kept = kept; s.sawPressure = true; } } catch (err) { /* 없으면 0 부터 */ }
  var strip = null;

  function now() { return Date.now(); }
  function pen() { return window.FomsPen || null; }
  function editing() { var p = pen(); return !!(p && p.editing && p.editing()); }
  function inking() { var p = pen(); return !!(p && p.inking && p.inking()); }
  function num(v) { return typeof v === 'number' && !isNaN(v); }
  function keep() { // 본 최대 필압을 이 기기에 적어 둔다(다음에 열 때 첫 선부터 문턱이 맞게) — 0.05 넘게 늘 때만
    if (s.maxP - s.kept < 0.05) { return; }
    s.kept = s.maxP;
    try { window.localStorage.setItem(KEY, String(Math.min(1, s.maxP))); } catch (err) { /* 못 적어도 그대로 */ }
  }
  function gate(held) { return Math.min(held ? P_KEEP : P_ON, s.maxP * P_PART); } // 필압 문턱(held = 쓰는 중인 선이 있다)
  function rub(e) { return !!e && e.pointerType === 'pen' && ((num(e.buttons) && (e.buttons & 32) > 0) || e.button === 5); } // 지우개 값(닿음은 contact 가 본다)
  function contact(e, held) {
    if (!e || e.pointerType === 'touch') { return false; }
    if (num(e.buttons) && !(e.buttons & (e.pointerType === 'pen' ? 33 : 1))) { return false; } // 펜 끝(1) · 지우개(32) — 마우스는 왼쪽만
    if (e.pointerType !== 'pen' || !num(e.pressure)) { return true; }
    if (e.pressure > 0 && num(e.buttons)) { s.sawPressure = true; if (e.pressure > s.maxP) { s.maxP = e.pressure; keep(); } }
    return s.sawPressure ? e.pressure > 0 && e.pressure >= gate(held) : true;
  }
  function verdict(e, why) { // 이 사건의 판정(버린 까닭) — 띠가 이미 줄을 만들었으면 그 줄에 적는다
    s.verdict = { ev: e, why: why };
    var last = rows[rows.length - 1];
    if (last && last.ev === e) { last.why = why; render(); }
  }

  // ── ① 닿음 문 — 'ok' 면 지금처럼, 아니면 pen-ink.js 가 그 사건을 버린다 ──
  function down(e) {
    if (contact(e)) { s.pending = null; open(e); return 'ok'; }
    s.pending = e.pointerId; // 늦게 닿으면(pointerdown 없이) 새 선
    verdict(e, '안 닿음 — 안 씀');
    return 'no';
  }
  // a = 쓰는 중인 선(없으면 null). 'end' = 닿음이 끊겼다 — 선을 끝낸다 · 'start' = pointerdown 없이 다시 닿았다 — 새 선
  function move(e, a) {
    if (!e || e.pointerType === 'touch') { return 'ok'; }
    var on = contact(e, !!(a && a.id === e.pointerId));
    if (a && a.id === e.pointerId) {
      if (on) { return 'ok'; }
      s.pending = e.pointerId;
      verdict(e, '떨어짐 — 선 끝');
      shut('lift');
      return 'end';
    }
    if (!a && on && s.pending === e.pointerId) { s.pending = null; verdict(e, '다시 닿음 — 새 선'); open(e); return 'start'; }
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
    // 두 손가락(벌리기 · 오므리기)은 크기를 보지 않는다 — 이 판은 손끝도 반지름 19 ~ 61px 로 잡힌다(12-17 기기 실측, 사장님 "두 손가락이면 받기")
    var two = all >= 2;
    if (!s.bad || (two && s.why === '손바닥(넓음)')) {
      s.why = inking() ? '펜 쓰는 중' : !two && (wide(e.changedTouches) || wide(e.touches)) ? '손바닥(넓음)' : now() - s.penAt < NEAR_MS ? '펜 가까움' : '';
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
    if (e.pointerType === 'pen') { s.penAt = now(); span(e); take(e); }
    if ((e.type === 'pointerup' || e.type === 'pointercancel') && log.rec && log.rec.id === e.pointerId) { shut(e.type === 'pointerup' ? 'up' : 'cancel'); }
    if ((e.type === 'pointerup' || e.type === 'pointercancel') && s.pending === e.pointerId) { s.pending = null; }
    if (!editing()) { return; }
    if (e.type === 'pointercancel' && e.pointerType !== 'touch') { n.cancel += 1; } // 펜 · 마우스 줄이 끊김(손 pointer 는 touch 줄로 본다)
    if (e.type === 'lostpointercapture' && e.pointerType !== 'touch' && inking()) { n.lost += 1; } // 쓰는 중 잡기 풀림만(뗀 뒤 풀림은 늘 온다)
    if (e.pointerType === 'pen' && (e.type === 'pointerdown' || e.type === 'pointermove')) { n[contact(e, inking()) ? 'penOn' : 'penHover'] += 1; }
    if (e.pointerType !== 'touch' || e.type !== 'pointermove') { note(e); }
  }
  function onTouch(e) { if (editing()) { note(e); } }
  function onMenu(e) { // 쓰는 화면에서 손바닥을 오래 대도 길게 누르기 메뉴 · 글 고르기가 펜 줄을 끊지 않게
    var t = e && e.target;
    if (editing() && t && typeof t.closest === 'function' && t.closest('[data-pp-viewer]') && e.preventDefault) { e.preventDefault(); }
  }

  // ── 획 요약(LOG 일 때 — pen.js 가 drain() 해서 보낸다) ──
  function pt(e) { return [e.timeStamp || now(), num(e.pressure) ? Math.round(e.pressure * 1000) : -1, num(e.buttons) ? e.buttons : -1, e.clientX || 0, e.clientY || 0, contact(e, inking()) ? 1 : 0]; }
  function take(e) { // 펜 사건마다 — 고리(마지막 9개) · 쓰는 중 필압 폭 · 처음 4개 · 획 밖 뜬 채 눌린 사건
    if (!LOG || (e.type !== 'pointerdown' && e.type !== 'pointermove' && e.type !== 'pointerup')) { return; }
    var v = pt(e);
    log.ring.push(v);
    if (log.ring.length > 9) { log.ring.shift(); }
    var r = log.rec;
    if (!r) { if (num(e.buttons) && (e.buttons & 1)) { log.hv += 1; log.hvEv = e; } return; } // 이 사건이 곧 선을 열면 open() 이 도로 뺀다
    if (!v[5] || r.ev === e) { return; } // 선을 연 사건은 open() 이 이미 셌다(리스너 차례가 어느 쪽이든 한 번)
    r.n += 1; r.lo = Math.min(r.lo, v[1]); r.hi = Math.max(r.hi, v[1]);
    if (r.last) { r.len += Math.sqrt(Math.pow(v[3] - r.last[0], 2) + Math.pow(v[4] - r.last[1], 2)); }
    r.last = [v[3], v[4]];
    if (r.hd.length < 4) { r.hd.push(v); }
  }
  function open(e) { // 닿음 문이 새 선을 연 순간(pointerdown · 늦은 닿음)
    if (!LOG || !e || e.pointerType !== 'pen' || (log.rec && log.rec.ev === e)) { return; } // 늦은 닿음은 move 'start' 뒤 down 도 부른다 — 한 번만
    if (log.rec) { shut('again'); }
    var v = pt(e);
    var b = log.end;
    log.rec = { ev: e, id: e.pointerId, at: v[0], x: v[3], y: v[4], n: 1, lo: v[1], hi: v[1], len: 0, last: [v[3], v[4]], hd: [v],
      gap: b ? Math.round(v[0] - b[0]) : -1, dist: b ? Math.round(Math.sqrt(Math.pow(v[3] - b[1], 2) + Math.pow(v[4] - b[2], 2))) : -1, hv: log.hv - (log.hvEv === e ? 1 : 0), how: e.type === 'pointerdown' ? 'down' : 'late' };
    log.hv = 0;
  }
  function rel(list, t, x, y) { var o = []; list.forEach(function (v) { o.push(Math.round(v[0] - t), v[1], v[2], Math.round(v[3] - x), Math.round(v[4] - y), v[5]); }); return o; }
  function shut(how) { // 선이 끝난 순간 — 요약 하나를 줄에 세운다(최대 40개, 넘으면 오래된 것부터 버림)
    var r = log.rec;
    log.rec = null;
    if (!LOG || !r) { return; }
    var e = log.ring[log.ring.length - 1] || [r.at, 0, 0, r.x, r.y, 0];
    log.end = [e[0], e[3], e[4]];
    log.q.push({ st: r.how, end: how, dur: Math.round(e[0] - r.at), n: r.n, plo: r.lo > 1000 ? -1 : r.lo, phi: r.hi, len: Math.round(r.len),
      gap: r.gap, dist: r.dist, hv: r.hv, gon: Math.round(gate(false) * 1000), gkeep: Math.round(gate(true) * 1000), maxp: Math.round(s.maxP * 1000),
      hd: rel(r.hd, r.at, r.x, r.y), tl: rel(log.ring.slice(-8), e[0], e[3], e[4]) });
    if (log.q.length > 40) { log.q.shift(); }
  }
  function drain() { // pen.js 가 2초마다 — 쌓인 획 요약(최대 20개)과 기기 머리
    var nav = window.navigator || {};
    return { dev: { dpr: window.devicePixelRatio || 1, w: window.innerWidth || 0, h: window.innerHeight || 0, tp: nav.maxTouchPoints || 0, pon: Math.round(P_ON * 1000), pkeep: Math.round(P_KEEP * 1000) },
      strokes: log.q.splice(0, 20) };
  }

  // ── ③ 진단 띠 ──
  function span(e) { // 단추가 눌린 채 온 펜 사건 한 묶음(닿음 ~ 뗌)의 필압 폭 — 뜬 채 그려진 묶음과 눌러 쓴 묶음을 사진으로 가른다
    if (!DEBUG || !num(e.pressure)) { return; }
    if (num(e.buttons) && (e.buttons & 1) && e.type !== 'pointerup') {
      if (!s.run) { s.run = { lo: e.pressure, hi: e.pressure, n: 0 }; }
      s.run.lo = Math.min(s.run.lo, e.pressure); s.run.hi = Math.max(s.run.hi, e.pressure); s.run.n += 1;
    } else if (s.run) { s.lastRun = s.run; s.run = null; }
  }
  function extra() { // 다른 파일 진단 줄(쓸 때 지연 · 펜 찍기) — 있으면 같이
    var out = [];
    var r = s.run || s.lastRun;
    out.push('필압 최대 ' + f2(s.maxP) + ' · 문턱 ' + f2(gate(false)) + '/' + f2(gate(true)) + (r ? ' · 지난 묶음 ' + f2(r.lo) + '~' + f2(r.hi) + ' (' + r.n + ')' : ''));
    [window.FomsPenStat, window.FomsPenTapStat].forEach(function (x) { try { if (x && x.line) { out.push(x.line()); } } catch (err) { /* 진단 줄일 뿐 */ } });
    return out;
  }
  function f2(v) { return num(v) ? v.toFixed(2) : '-'; }
  function size(a, b) { return (num(a) ? Math.round(a) : '-') + '×' + (num(b) ? Math.round(b) : '-'); }
  function line(e) {
    if (e.type.indexOf('touch') === 0) {
      var t = (e.changedTouches && e.changedTouches[0]) || {};
      return e.type + ' 손 ' + (e.touches ? e.touches.length : 0) + ' r' + size(t.radiusX, t.radiusY) + ' id' + (num(t.identifier) ? t.identifier : '-');
    }
    return e.type + ' ' + e.pointerType + ' b' + (num(e.buttons) ? e.buttons : '-') + ' p' + f2(e.pressure) + ' ' + size(e.width, e.height) +
      ' id' + e.pointerId + ' ' + (!contact(e, inking()) ? '안 닿음' : rub(e) ? '지우개' : '닿음');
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
    strip.textContent = [head(), count].concat(extra(), rows.map(function (r) { return r.text + (r.times > 1 ? ' ×' + r.times : '') + (r.why ? ' — ' + r.why : ''); })).join('\n');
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

  window.FomsPenTouch = { down: down, move: move, refuse: refuse, contact: contact, rub: rub, drain: drain, DEBUG: DEBUG, LOG: LOG, NEAR_MS: NEAR_MS, PALM_R: PALM_R, P_ON: P_ON, P_KEEP: P_KEEP };
})();
