/* 생산 화면 펜으로 찍기 — 사장님 2026-11-29 "펜으로 찍었을 때 선택이 잘 안되고 늦어"(공장 태블릿 · 능동 펜). 펜(pointerType 'pen')만 바꾼다 —
 * 손가락 · 마우스는 지금 그대로(브라우저 click 하나로 받는다).
 * 까닭(안드로이드 크롬 — 닿은 펜은 터치 길로 가고 click 은 GestureTap 이 만든다, Chromium ui/events/gesture_detection):
 *   ① 닿은 채 펜 slop(12dp — gesture_configuration_android.cc) 넘게 움직이면(펜 끝 떨림 · 미끄러짐 · 떠 있다 닿는 사이 움직임) click 이 안 난다 —
 *      끌기를 허용하는 칸(쓰기 머리 줄은 overflow-x: auto)이면 pointercancel 로 끝나 pointerup 도 없다(touchend 만 온다).
 *   ② 500ms 넘게 대고 있으면 길게 누름(contextmenu · 글 고르기)이라 click 이 없다.
 *   ③ 펜 끝은 가늘어 단추 사이 틈(머리 줄 1 ~ 6px · 머리 줄 위아래 4px)에 떨어지면 아무것도 안 눌린다.
 * 그래서: 펜 pointerdown 자리의 단추(틈이면 SNAP px 안 가장 가까운 단추)를 잡아 두고, 뗀 자리(pointerup — 끌기로 끝났으면 touchend)가 그 단추 안
 * (가장자리 NEAR px 여유)이고 MOVE px · HOLD ms 안이면 그때 바로 그 단추를 누른다(el.click()). 뒤따라 오는 브라우저 click 은 한 번 막는다(두 번 실행 없음).
 * 손대지 않는 곳: 쓰는 그림 칸(무대 [data-pp-v-zoom] — 펜 선은 foms-production-pen-ink.js 몫) · pointerdown 을 이미 가져간 곳(defaultPrevented) · 글 칸 ·
 * 잠긴 단추 · 펜 옆 단추(button > 0). 누르는 동안 단추에 .is-pen-down(꼴은 pen-record.css — 쓰기 머리 줄만).
 * 손가락(2026-12-31 사장님 "펜이나 손가락으로 버튼이 간헐적으로 안 눌려"): 손바닥 · 다른 손가락이 같이 닿아 있거나, 창 안 단추에서 미끄러지거나, 0.5초 넘게 대면
 *   브라우저가 click 을 안 낸다. 창(도면 크게 보기 · 확인 창) 안 단추와 손이 둘 이상 닿은 때만 뗀 자리에서 바로 누른다. 목록에서 한 손가락은 브라우저 그대로(굴리기).
 * ?pendebug=1 일 때만 센다 — window.FomsPenTapStat.line()(진단 띠가 읽는다, 평소 값 0 · 요청 0). 문서에 한 번만 묶는다(셸 조각 교체에도). */
(function () {
  'use strict';
  if (window.FomsPenTapStat) { return; }

  var SNAP = 8; // 틈에 떨어진 펜 끝 → 이 거리 안 가장 가까운 단추
  var NEAR = 8; // 뗀 자리가 단추 밖이어도 이만큼은 같은 단추
  var MOVE = 24; // 닿은 동안 이보다 많이 움직이면 끌기(찍기 아님)
  var HOLD = 1200; // 이보다 오래 대고 있으면 찍기 아님
  var FIRM = 0.04; // 눌렀다고 보는 필압(11-29 공장 태블릿 사진: 찍는 순간 0.07, 펜을 드는 동안 0.01 이 17번 — 떠서 멀어지는 움직임까지 '끌기'로 세어 찍기가 버려졌다)
  var GUARD = 800; // 내가 누른 뒤 이 안에 오는 브라우저 click 하나는 막는다
  var ACT = 'button, a[href], [role="button"], [role="tab"], summary, label, input[type="checkbox"], input[type="radio"]';
  var SKIP = '[data-pp-v-zoom], [contenteditable="true"], [data-foms-pen-tap-off]';
  var WINDOW = '[data-pp-viewer], [role="dialog"]';
  var PALM_W = 130; // 닿은 폭(px)이 이보다 넓으면 손바닥 — 이 판은 손끝도 122px 까지 잡힌다(pen-touch.js 12-17 실측)
  var DEBUG = /[?&]pendebug=1(&|$)/.test(String((window.location && window.location.search) || ''));
  var cand = null; // 지금 대고 있는 펜 {id, el, x, y, t, maxd, snapped, cancelled}
  var fingers = {}; // 단추에 대고 있는 손가락들 {pointerId: {el, x, y, t, maxd, win, multi}}
  var touching = {}; // 지금 닿은 손(손바닥 포함) 번호
  var guard = null; // 브라우저 click 을 막을 찍기 {el, snapped, until}
  var firing = false;
  var n = { tries: 0, hits: 0, native: 0, early: 0, move: 0, out: 0, long: 0, gap: 0, stage: 0, ms: [] };

  function now() { return window.performance && performance.now ? performance.now() : Date.now(); }
  function actOf(node) {
    var el = node && node.nodeType === 1 && typeof node.closest === 'function' ? node.closest(ACT) : null;
    if (!el || el.closest(SKIP) || el.disabled) { return null; }
    return el;
  }
  function gapTo(el, x, y) { // 점과 단추 상자 사이 거리(안이면 0)
    var r = (el.classList && el.classList.contains('fph-rv__go') && el.parentElement || el).getBoundingClientRect(); // 재시공 · AS 카드 링크는 제 상자가 없다(display: contents) — 카드로 잰다
    if (!r.width || !r.height) { return Infinity; }
    var dx = x < r.left ? r.left - x : x > r.right ? x - r.right : 0;
    var dy = y < r.top ? r.top - y : y > r.bottom ? y - r.bottom : 0;
    return Math.sqrt(dx * dx + dy * dy);
  }
  function nearest(x, y, reach) { // 틈 — 둘레 여덟 점에서 찾은 단추 중 가장 가까운 것(reach 안)
    if (typeof document.elementFromPoint !== 'function') { return null; }
    var best = null;
    var bestD = reach + 0.01;
    [reach / 2, reach].forEach(function (d) {
      [[d, 0], [-d, 0], [0, d], [0, -d], [d, d], [-d, d], [d, -d], [-d, -d]].forEach(function (o) {
        var el = actOf(document.elementFromPoint(x + o[0], y + o[1]));
        var g = el ? gapTo(el, x, y) : Infinity;
        if (el && g < bestD) { best = el; bestD = g; }
      });
    });
    return best;
  }
  function press(el, on) { if (el && el.classList) { el.classList.toggle('is-pen-down', on); } }
  function drop() { if (cand) { press(cand.el, false); } cand = null; }
  function count(key) { if (DEBUG) { n[key] += 1; } }
  function track(t0) { // 찍기 → 다음 그림(누른 뒤 화면이 바뀐 첫 틀)
    if (!DEBUG || typeof window.requestAnimationFrame !== 'function') { return; }
    window.requestAnimationFrame(function () { n.ms.push(Math.round(now() - t0)); if (n.ms.length > 200) { n.ms.shift(); } });
  }

  function fingerDown(e) {
    if (e.isPrimary) { Object.keys(fingers).forEach(function (id) { press(fingers[id].el, false); }); touching = {}; fingers = {}; } // 첫 손 = 새 묶음(끝을 못 봤어도 여기서 푼다)
    touching[e.pointerId] = true;
    var multi = Object.keys(touching).length > 1;
    if (multi) { Object.keys(fingers).forEach(function (id) { fingers[id].multi = true; }); }
    var ink = window.FomsPen && window.FomsPen.inking && window.FomsPen.inking();
    var el = cand || ink || e.defaultPrevented || e.width > PALM_W ? null : actOf(e.target); // 펜이 닿아 있는 동안 온 손은 손날
    if (el) { fingers[e.pointerId] = { el: el, x: e.clientX, y: e.clientY, t: now(), maxd: 0, win: !!el.closest(WINDOW), multi: multi }; press(el, fingers[e.pointerId].win); }
  }
  function fingerUp(e) {
    var f = fingers[e.pointerId];
    delete fingers[e.pointerId];
    delete touching[e.pointerId];
    if (f) { press(f.el, false); }
    if (!f || e.type !== 'pointerup' || !(f.win || f.multi)) { return; }
    var moved = Math.max(f.maxd, Math.sqrt(Math.pow(e.clientX - f.x, 2) + Math.pow(e.clientY - f.y, 2)));
    if (now() - f.t > HOLD || moved > MOVE || !f.el.isConnected || f.el.disabled || gapTo(f.el, e.clientX, e.clientY) > NEAR) { return; }
    hit(f.el, false, e.clientX, e.clientY, true);
  }
  function hit(el, snapped, x, y, finger) { // 단추를 바로 누르고 뒤따라 올 브라우저 click 을 막을 준비
    guard = { el: el, snapped: snapped, x: x, y: y, finger: finger, until: now() + GUARD };
    firing = true;
    try { el.click(); } finally { firing = false; }
  }

  function onDown(e) {
    if (e.pointerType === 'touch') {
      if (guard && guard.finger) { guard = null; } // 새 손가락 누름 — 앞 손가락 것의 뒤따라온 click 은 이미 지나갔다([닫기] 뒤 같은 자리 카드)
      fingerDown(e); return;
    }
    if (e.pointerType === 'mouse') { guard = null; } // 마우스 누름 — 앞 펜 찍기의 click 막기는 끝(손바닥 touch 는 펜과 같이 올 수 있어 그대로)
    if (e.pointerType !== 'pen') { return; }
    guard = null;
    drop();
    if (e.button > 0 || !e.isPrimary) { return; }
    if (e.defaultPrevented) { if (DEBUG && nearest(e.clientX, e.clientY, SNAP)) { count('stage'); } return; } // 쓰는 그림 칸이 가져간 누름 — 단추 가까이면 '그림 칸이 먹음'
    var hit = e.target && e.target.nodeType === 1 && typeof e.target.closest === 'function' ? e.target.closest(ACT) : null;
    var el = actOf(e.target);
    var snapped = false;
    if (hit && !el) { return; } // 잠긴 단추 · 무대 위 — 옆 단추로 옮기지 않는다
    if (!el) {
      if (e.target && e.target.closest && e.target.closest(SKIP + ', input, textarea, select')) { return; }
      el = nearest(e.clientX, e.clientY, SNAP);
      snapped = !!el;
      if (!el) { if (DEBUG && nearest(e.clientX, e.clientY, SNAP * 2)) { count('tries'); count('gap'); } return; }
    }
    count('tries');
    cand = { id: e.pointerId, el: el, x: e.clientX, y: e.clientY, t: now(), maxd: 0, snapped: snapped, cancelled: false, felt: e.pressure > 0,
      firm: e.pressure >= FIRM, lx: e.clientX, ly: e.clientY };
    press(el, true);
  }
  function retarget(e) { // 뜬 채(약한 필압) 온 누름 뒤 진짜로 눌린 자리 — 거기 단추로 다시 잡는다(없으면 처음 단추 그대로)
    var el = actOf(typeof document.elementFromPoint === 'function' ? document.elementFromPoint(e.clientX, e.clientY) : null);
    var snapped = false;
    if (!el) { el = nearest(e.clientX, e.clientY, SNAP); snapped = !!el; }
    if (el && el !== cand.el) { press(cand.el, false); cand.el = el; cand.snapped = snapped; press(el, true); }
    cand.x = e.clientX; cand.y = e.clientY; cand.maxd = 0;
  }
  function onMove(e) {
    var f = fingers[e.pointerId];
    if (f) { f.maxd = Math.max(f.maxd, Math.sqrt(Math.pow(e.clientX - f.x, 2) + Math.pow(e.clientY - f.y, 2))); return; }
    if (!cand || e.pointerId !== cand.id) { return; }
    var p = typeof e.pressure === 'number' ? e.pressure : null;
    if (p !== null && p >= FIRM && !cand.firm && !cand.cancelled) { cand.firm = true; retarget(e); } // 늦게 눌림 — 그 자리부터 다시 센다
    if (p !== null && p > 0 && p < FIRM && cand.firm && !cand.cancelled) { count('early'); finish(cand.lx, cand.ly); return; } // 눌렀다 약해짐 = 뗌(떠서 멀어지는 움직임은 안 센다)
    var d = Math.sqrt(Math.pow(e.clientX - cand.x, 2) + Math.pow(e.clientY - cand.y, 2));
    if (d > cand.maxd) { cand.maxd = d; }
    if (p === null || p >= FIRM || !cand.firm) { cand.lx = e.clientX; cand.ly = e.clientY; }
    // 펜을 들었는데 기기가 up 을 늦게 주는 꼴 — 필압이 있던 누름에서 필압 0 이 오면 그때를 뗀 때로 본다(pen-input 의 닿음 판정
    // foms-production-pen-touch.js 와 같은 식: 필압을 한 번이라도 본 뒤에만, 필압을 늘 0 으로 주는 기기는 up 만 본다)
    if (typeof e.pressure === 'number') {
      if (e.pressure > 0) { cand.felt = true; } else if (cand.felt && !cand.cancelled) { count('early'); finish(e.clientX, e.clientY); }
    }
  }
  function finish(x, y) {
    var c = cand;
    drop();
    var moved = Math.max(c.maxd, Math.sqrt(Math.pow(x - c.x, 2) + Math.pow(y - c.y, 2)));
    if (now() - c.t > HOLD) { count('long'); return; }
    if (moved > MOVE) { count('move'); return; }
    if (!c.el.isConnected || c.el.disabled || gapTo(c.el, x, y) > NEAR + (c.snapped ? SNAP : 0)) { count('out'); return; }
    var t0 = now();
    hit(c.el, c.snapped, x, y);
    count('hits');
    track(t0);
  }
  function onUp(e) {
    if (e.pointerType === 'touch') { fingerUp(e); return; }
    if (!cand || e.pointerId !== cand.id) { return; }
    finish(e.clientX, e.clientY);
  }
  function onCancel(e) { // 브라우저가 끌기로 가져갔다 — 뗀 자리는 touchend 로 본다(펜도 터치 사건을 낸다)
    if (e.pointerType === 'touch') { fingerUp(e); return; }
    if (cand && e.pointerId === cand.id) { cand.cancelled = true; press(cand.el, false); }
  }
  function rolls(el) { // 이 단추를 밀면 굴러갈 화면이 있나 — 고정 창(크게 보기 · 확인 창) 안이고 그 사이에 넘치는 칸이 없으면 없다
    for (var p = el; p && p.nodeType === 1 && p !== document.documentElement; p = p.parentElement) {
      var cs = window.getComputedStyle(p);
      if (/auto|scroll/.test(cs.overflowY) && p.scrollHeight > p.clientHeight || /auto|scroll/.test(cs.overflowX) && p.scrollWidth > p.clientWidth) { return true; }
      if (cs.position === 'fixed') { return false; }
    }
    return true;
  }
  function fingerOf(e) { // 이 touch 사건이 단추에 댄 손가락의 것이면 그 손가락(터치 번호와 pointerId 가 달라 단추로 찾는다)
    var ids = Object.keys(fingers);
    for (var i = 0; i < ids.length; i += 1) { if (e.target && fingers[ids[i]].el.contains && fingers[ids[i]].el.contains(e.target)) { return fingers[ids[i]]; } }
    return null;
  }
  function onTouchStart(e) { // 굴러갈 것이 없는 자리(크게 보기 [도면팀에 수정 요청] 등)는 닿을 때부터 끌기를 막는다 — 뜬 채 온 펜이 MOVE 넘게 흔들려도
    // 필압 길이 안 끊긴다(12-21 · 12-23 두 번 안 눌림). 굴러가는 자리는 onTouchMove 가 맡는다
    var f = fingerOf(e);
    if (f) { if (e.cancelable && f.win && !rolls(f.el)) { e.preventDefault(); } return; }
    if (!cand || cand.cancelled || !e.cancelable || rolls(cand.el)) { return; }
    var t = e.changedTouches && e.changedTouches[0];
    if (t && t.touchType && t.touchType !== 'stylus') { return; }
    e.preventDefault();
  }
  function onTouchMove(e) { // 떠서 온 펜이 몇 px 흔들리면 브라우저가 끌기로 가져가(pointercancel) 찍기가 끊긴다(12-21) — 찍기로 보는 거리(MOVE)까지만 끌기를 막는다.
    // 그보다 밀면 막지 않아 브라우저가 화면을 굴린다. touchstart 를 막으면 목록 줄(링크) 위에서 펜 스크롤이 아예 안 된다(12-23)
    if (!cand || cand.cancelled || cand.maxd > MOVE || !e.cancelable) { return; }
    var t = e.changedTouches && e.changedTouches[0];
    if (t && t.touchType && t.touchType !== 'stylus') { return; }
    e.preventDefault();
  }
  function onTouchEnd(e) {
    if (!cand || !cand.cancelled) { return; }
    var t = e.changedTouches && e.changedTouches[0];
    if (!t) { drop(); return; }
    finish(t.clientX, t.clientY);
  }
  function onClick(e) { // 내가 이미 누른 찍기의 브라우저 click — 같은 단추(틈에서 옮긴 찍기면 단추 아닌 곳)에 온 것 한 번만 막는다
    if (firing || !guard) { return; }
    var g = guard;
    if (now() > g.until) { guard = null; return; }
    var t = e.target;
    var same = e.isTrusted && e.detail > 0 && Math.abs(e.clientX - g.x) <= NEAR && Math.abs(e.clientY - g.y) <= NEAR; // 누르자마자 그 자리 단추가 바뀌었다([취소] → [닫기]) — 같은 누름의 click 이다
    if (!(same || t === g.el || (g.el.contains && g.el.contains(t)) || (g.snapped && !actOf(t)))) { return; }
    guard = null;
    count('native');
    e.preventDefault();
    e.stopImmediatePropagation();
  }
  function onMenu(e) { if (cand && !cand.cancelled) { e.preventDefault(); } } // 단추를 펜으로 길게 댐 — 메뉴 · 글 고르기 대신 찍기로

  if (typeof document.addEventListener === 'function') {
    document.addEventListener('pointerdown', onDown); // 거품 단계 — 무대(pen-ink)가 가져갔는지(defaultPrevented) 본 뒤
    document.addEventListener('pointermove', onMove, { passive: true });
    document.addEventListener('pointerup', onUp);
    document.addEventListener('pointercancel', onCancel);
    document.addEventListener('touchstart', onTouchStart, { passive: false });
    document.addEventListener('touchmove', onTouchMove, { passive: false });
    document.addEventListener('touchend', onTouchEnd, { passive: true });
    document.addEventListener('contextmenu', onMenu);
    document.addEventListener('keydown', function () { guard = null; });
  }
  if (typeof window.addEventListener === 'function') { window.addEventListener('click', onClick, true); } // 잡기 단계 맨 앞(다른 click 듣는 곳보다 먼저)

  window.FomsPenTapStat = {
    line: function () {
      if (!DEBUG) { return ''; }
      var ms = n.ms;
      var avg = ms.length ? Math.round(ms.reduce(function (a, b) { return a + b; }, 0) / ms.length) : 0;
      var max = ms.length ? Math.max.apply(null, ms) : 0;
      var miss = n.move + n.out + n.long + n.gap + n.stage;
      return '펜 찍기 ' + n.tries + ' · 됨 ' + n.hits + '(브라우저 click 도 옴 ' + n.native + ' · 필압 약해져 뗌 ' + n.early + ') · 안 됨 ' + miss + '(움직임 ' + n.move + ' · 밖에서 뗌 ' + n.out +
        ' · 오래 댐 ' + n.long + ' · 틈 ' + n.gap + ' · 그림 칸이 먹음 ' + n.stage + ') · 반응 평균 ' + avg + 'ms 최대 ' + max + 'ms';
    },
    counts: function () { return DEBUG ? JSON.parse(JSON.stringify(n)) : null; }
  };
})();
