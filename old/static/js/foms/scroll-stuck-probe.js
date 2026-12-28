/**
 * 스크롤 멈춤 기록(사장님 2026-12-14 '위아래 스크롤 안됨' — 관리자 폰, 화면을 열자마자 가끔, 껐다 켜면 풀림).
 * 손가락으로 위아래로 충분히 밀었는데 화면이 끝에 닿은 것도 아니면서 하나도 안 움직이면, 그 순간의
 * 잠금 표시(html · body class) · overflow · 열린 창 · 손가락 아래 요소 이름을 /api/foms/rum 에 'STUCK' 한 줄로 보낸다.
 * 사람 · 주문 정보는 담지 않는다. 한 화면에 한 번, 한 창(탭)에 세 번까지만.
 * 멈춤이 아닌 것은 보내지 않는다(사장님 2026-12-20 '출고 화면 기록도 정리해'):
 *  - 진짜 열린 창이 있을 때 — 뒤 화면은 일부러 고정이고, 창 위에서 쓸어내리는 건 닫는 손짓이다.
 *  - 아래 탭 줄처럼 고정된(position: fixed) 곳에서 밀기 시작했을 때 — 원래 화면이 따라 움직이지 않는다.
 *  - 손을 뗀 뒤 화면이 바뀌어 내릴 것이 없어졌을 때(탭 · 날짜 이동 중).
 * 창이 닫혔는데 잠금 표시만 남은 멈춤(12-19 시공 화면 foms-cgate-open)은 그대로 잡힌다.
 */
(function () {
  'use strict';
  if (!('ontouchstart' in window) || !navigator.sendBeacon) return;

  var ENDPOINT = '/api/foms/rum';
  var MIN_SWIPE_PX = 60;
  var SESSION_KEY = 'foms-scroll-stuck-sent';
  var SESSION_MAX = 3;
  var OVERLAYS = 'dialog[open], .modal.show, .offcanvas.show, [aria-modal="true"], [role="dialog"], [role="alertdialog"]';
  var NAME_BAD = /[^\w\-#. :]/g;
  var sentThisPage = false;
  var start = null;

  function clean(text, limit) { return String(text || '').replace(NAME_BAD, '').slice(0, limit); }

  function nameOf(el) {
    if (!el || !el.tagName) return '';
    var cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
    return clean(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : ''), 80);
  }

  function visible(el) { return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length); }

  // 닫힌 창도 DOM 에 남아 화면 밖으로 밀려 있거나 visibility: hidden 이다(출고 폰 창 .ship-ph-drw) — 진짜 보이는 것만.
  function openOverlays() {
    return Array.prototype.filter.call(document.querySelectorAll(OVERLAYS), function (el) {
      if (el.getAttribute('aria-hidden') === 'true' || !visible(el)) return false;
      var cs = getComputedStyle(el);
      return cs.visibility !== 'hidden' && cs.display !== 'none';
    });
  }

  function inFixed(el) {
    for (var n = el; n && n.nodeType === 1 && n !== document.body; n = n.parentElement) {
      if (getComputedStyle(n).position === 'fixed') return true;
    }
    return false;
  }

  function scrollParents(el) {
    var list = [];
    for (var n = el; n && n !== document.body && n.nodeType === 1; n = n.parentElement) {
      if (n.scrollHeight > n.clientHeight + 2) list.push({ el: n, top: n.scrollTop });
    }
    return list;
  }

  function sessionCount(add) {
    try {
      var n = Number(window.sessionStorage.getItem(SESSION_KEY)) || 0;
      if (add) window.sessionStorage.setItem(SESSION_KEY, String(n + 1));
      return n;
    } catch (e) { return add ? 0 : SESSION_MAX; }
  }

  function send(dy, under) {
    sentThisPage = true;
    sessionCount(true);
    var root = document.scrollingElement || document.documentElement;
    var overlays = openOverlays().slice(0, 5).map(nameOf);
    var body = {
      metric: 'STUCK',
      value: Math.min(120000, Math.round(performance.now())),
      path: window.location.pathname,
      viewport: window.innerWidth + 'x' + window.innerHeight,
      stuck: {
        html: clean(document.documentElement.className, 200),
        body: clean(document.body.className, 200),
        hov: getComputedStyle(document.documentElement).overflowY,
        bov: getComputedStyle(document.body).overflowY,
        ov: overlays,
        under: under,
        y: Math.round(window.scrollY),
        max: Math.round(root.scrollHeight - window.innerHeight),
        dy: Math.round(dy),
      },
    };
    navigator.sendBeacon(ENDPOINT, new Blob([JSON.stringify(body)], { type: 'application/json' }));
  }

  document.addEventListener('touchstart', function (ev) {
    if (sentThisPage || ev.touches.length !== 1 || sessionCount(false) >= SESSION_MAX) { start = null; return; }
    var p = ev.touches[0];
    if (inFixed(ev.target)) { start = null; return; }  // 아래 탭 줄 · 떠 있는 단추에서 시작한 손짓
    start = { x: p.clientX, y: p.clientY, sy: window.scrollY, parents: scrollParents(ev.target), under: nameOf(ev.target) };
  }, { passive: true });

  document.addEventListener('touchend', function (ev) {
    var s = start;
    start = null;
    if (!s || !ev.changedTouches.length) return;
    var p = ev.changedTouches[0];
    var dy = p.clientY - s.y;
    if (Math.abs(dy) < MIN_SWIPE_PX || Math.abs(dy) < Math.abs(p.clientX - s.x) * 2) return;
    var root = document.scrollingElement || document.documentElement;
    var maxY = root.scrollHeight - window.innerHeight;
    if (maxY < 40) return;  // 내릴 것이 없는 화면
    if (dy < 0 ? s.sy >= maxY - 2 : s.sy <= 2) return;  // 이미 끝에 닿아 있었다
    if (Math.abs(window.scrollY - s.sy) > 1) return;
    if (s.parents.some(function (it) { return Math.abs(it.el.scrollTop - it.top) > 1; })) return;  // 안쪽 칸이 움직였다
    if (openOverlays().length) return;  // 창이 열려 있으면 뒤 화면 고정은 정상
    // 손을 떼고 0.4초 안에 관성으로라도 움직이면 멈춤이 아니다.
    window.setTimeout(function () {
      if (sentThisPage || Math.abs(window.scrollY - s.sy) > 1) return;
      if (root.scrollHeight - window.innerHeight < 40) return;  // 그사이 화면이 바뀌어 내릴 것이 없다
      send(dy, s.under);
    }, 400);
  }, { passive: true });
})();
