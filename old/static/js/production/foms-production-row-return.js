/* 생산 첫 화면 줄 누름 — 사장님 2026-12-22 "각 주문건 list가 테블릿에서 한번에 잘 눌러지지가 않아" · "escape 시 눌렀던 그 라인으로 돌아가게".
 * ① 누르는 즉시 그 줄에 .is-opening(home.css) — 작업 시트가 뜨기까지 0.5 ~ 1초 동안 화면이 그대로라 안 눌린 줄 알고 또 눌렀다.
 *    여는 중에 같은 줄을 또 누르면 막는다(새 이동이 앞 이동을 취소하고 처음부터 다시 받는다).
 * ② 누른 줄(작업 시트 주소 · 같은 주소 링크 중 몇째 · 화면 안 높이)과 첫 화면 주소를 sessionStorage 에 적고, 그 시트에서 돌아온 첫 화면이
 *    그 줄을 같은 높이로 굴린다. 굴린 값(y)이 아니라 줄로 찾는다 — 화면 밖 줄은 자리표시 키라(content-visibility) y 는 어긋난다.
 * ③ 손가락 누름이 줄 안 작은 단추('그 외 n건' · [AS 생산 완료] · 도면)로 끌려가면 되돌린다 — 크롬은 손가락 둘레에서 가장 가까운 단추를 골라 눌러
 *    (터치 보정) 줄 아래쪽을 누르면 작업 시트 대신 바뀐 것만 펼쳐졌다. 손가락이 정말 닿은 자리에 그 단추가 없으면 줄을 연다.
 * 작업 시트에도 이 파일을 싣는다 — '‹ 생산' 주소를 같은 기록으로 맞추고, 누르면 back 표를 단다(시트를 다시 읽어도 남는다). 셸 조각 교체로 다시 실행돼도 누름은 한 번만 묶는다. */
(function () {
  'use strict';
  var KEY = 'foms-prod-row-return';
  var KEEP_MS = 3 * 60 * 60 * 1000;
  var OPEN_MS = 5000; // 이동이 안 되면(연결 끊김) 다시 누를 수 있게
  var TOUCH_MS = 1500;
  var NEAR = 6; // 단추를 누르려다 이만큼 빗나간 것은 단추로 본다
  var SHEET = /^\/erp\/production\/sheet\/\d+\/?$/;
  var ROW = '.fph-dr, .fph-wi, .fph-qr, .fph-nx, .fpc-r, .foms-prod-home__job';

  function home() { return document.querySelector('[data-foms-prod-home]'); }
  function read() { try { return JSON.parse(window.sessionStorage.getItem(KEY) || 'null'); } catch (e) { return null; } }
  function drop() { try { window.sessionStorage.removeItem(KEY); } catch (e) { /* 저장 칸이 없으면 지울 것도 없다 */ } }
  function linksTo(root, path) {
    return [].slice.call(root.querySelectorAll('a[href]')).filter(function (a) { return a.pathname === path; });
  }
  function clearOpening() {
    [].slice.call(document.querySelectorAll('.is-opening')).forEach(function (el) { el.classList.remove('is-opening'); });
  }

  var touch = null; // 마지막 손가락 누름이 닿은 자리(보정 전) {x, y, at}
  function onTouch(e) {
    var t = e.touches && e.touches.length === 1 ? e.touches[0] : null;
    touch = t ? { x: t.clientX, y: t.clientY, at: Date.now() } : null;
  }
  function gap(el, x, y) { // 닿은 자리와 단추 상자 사이 거리(안이면 0)
    var r = el.getBoundingClientRect();
    return Math.max(r.left - x, x - r.right, r.top - y, y - r.bottom, 0);
  }
  function onPulled(e) { // 다른 click 듣는 곳보다 먼저(창 · 잡기 단계)
    var t = touch;
    touch = null;
    if (!t || Date.now() - t.at > TOUCH_MS || !e.target || typeof e.target.closest !== 'function') { return; }
    var root = home();
    var el = e.target.closest('button, a[href], [role="button"]');
    var hit = el && root && root.contains(el) ? document.elementFromPoint(t.x, t.y) : null;
    var row = hit ? hit.closest('.fph-dr, .fph-wi') : null;
    var link = !row ? null : (row.matches('a[href]') ? row : row.querySelector('a.fph-rv__go'));
    if (!link || el === link || el.contains(hit) || !row.contains(el) || gap(el, t.x, t.y) <= NEAR) { return; }
    e.preventDefault();
    e.stopImmediatePropagation();
    link.click();
  }

  function onClick(e) {
    var a = e.target && typeof e.target.closest === 'function' ? e.target.closest('a[href]') : null;
    var root = home();
    if (!a || !root || !root.contains(a) || !SHEET.test(a.pathname) || a.origin !== window.location.origin) { return; }
    if (e.defaultPrevented || e.button > 0 || e.ctrlKey || e.metaKey || e.shiftKey || a.target === '_blank') { return; }
    var row = a.closest(ROW) || a;
    if (row.classList.contains('is-opening')) { e.preventDefault(); return; }
    clearOpening();
    row.classList.add('is-opening');
    window.setTimeout(function () { row.classList.remove('is-opening'); }, OPEN_MS);
    try {
      window.sessionStorage.setItem(KEY, JSON.stringify({
        sheet: a.pathname, nth: linksTo(root, a.pathname).indexOf(a), top: Math.round(row.getBoundingClientRect().top),
        home: window.location.pathname + window.location.search, at: Date.now()
      }));
    } catch (err) { /* 저장 못 해도 이동은 그대로 */ }
  }

  function bindBack() { // 작업 시트의 '‹ 생산' — 이 시트를 연 첫 화면 주소로, 누르면 돌아온 표
    var back = document.querySelector('[data-foms-prod-back]');
    var rec = back ? read() : null;
    if (!rec || rec.sheet !== window.location.pathname || String(rec.home).split('?')[0] !== back.pathname) { return; }
    back.setAttribute('href', rec.home);
    back.addEventListener('click', function () {
      rec.back = 1;
      try { window.sessionStorage.setItem(KEY, JSON.stringify(rec)); } catch (e) { /* 표를 못 달면 앞 화면 주소로 가린다 */ }
    });
  }
  function cameBack(rec) { // 그 시트에서 돌아온 것만 — 다른 화면을 거쳐 온 첫 화면은 맨 위 그대로
    if (rec.back) { return true; }
    try { if (document.referrer && new URL(document.referrer).pathname === rec.sheet) { return true; } } catch (e) { /* 아래로 */ }
    var nav = window.performance && performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
    return !!nav && nav.type === 'back_forward';
  }
  function restore() {
    var root = home();
    var rec = root ? read() : null;
    if (!rec) { return; }
    drop();
    if (!(Date.now() - rec.at < KEEP_MS) || !cameBack(rec)) { return; }
    var same = linksTo(root, rec.sheet);
    var a = same[rec.nth] || same[0];
    if (!a) { return; } // 그 주문이 이 화면에서 빠졌다
    var grp = a.closest('[data-foms-home-grp].is-closed'); // 찾기 탭 — 접힌 묶음이면 펴고 간다
    var tog = grp && grp.querySelector('[data-foms-home-tog]');
    if (tog) { tog.click(); }
    var touched = false;
    ['pointerdown', 'wheel', 'keydown', 'touchstart'].forEach(function (n) {
      window.addEventListener(n, function () { touched = true; }, { once: true, passive: true, capture: true });
    });
    function go() {
      if (touched || !document.contains(a)) { return; }
      var off = (a.closest(ROW) || a).getBoundingClientRect().top - rec.top;
      if (Math.abs(off) > 1) { window.scrollBy({ top: off, left: 0, behavior: 'instant' }); } // 부트스트랩 :root 가 smooth 라 그냥 굴리면 아래쪽 줄까지 1 ~ 2초를 미끄러진다
    }
    go();
    // 위쪽 줄이 진짜 키로 커지거나 글꼴 · 띠가 늦게 앉으면 다시 맞춘다. 그사이 사람이 손대면 그만둔다.
    window.requestAnimationFrame(function () { go(); window.requestAnimationFrame(go); });
    [120, 400].forEach(function (ms) { window.setTimeout(go, ms); });
    if (document.readyState !== 'complete') { window.addEventListener('load', function () { window.setTimeout(go, 0); }, { once: true }); }
  }

  if (!window.__FOMS_PROD_ROW_RETURN) {
    window.__FOMS_PROD_ROW_RETURN = true;
    window.addEventListener('touchstart', onTouch, { passive: true, capture: true });
    window.addEventListener('click', onPulled, true);
    document.addEventListener('click', onClick);
    window.addEventListener('pageshow', function (e) { if (e.persisted) { clearOpening(); drop(); } }); // 뒤로 — 브라우저가 굴린 자리째 되살린 화면
  }
  bindBack();
  restore();
})();
