/* 도면 작업실 "요청 · 알림" 서랍 — 새 수정 요청이 오면 다시 받아 와서 서랍을 연다(설계서 2026-12-20-drawing-request-drawer §4 · §10).
 * 공용 머리의 소켓(window.__appSocket)에 귀를 하나 더 단다(foms-floor-alarm.js bind 와 같은 식 — 소켓마다 한 번만).
 * 종류는 erp_notification 신호의 notification_type 칸(foms-drawing-alert.js 와 같은 칸)에서 읽는다.
 * 가운데 확인 창 · 소리는 지금 길(layout-head-init.js → FOMSDrawingAlert)이 한 번 낸다 — 여기서는 창 · 소리를 더 내지 않는다.
 * 신호를 놓쳤을 때: 소켓이 다시 붙을 때 · 탭이 다시 보일 때 · 종 숫자가 바뀔 때 다시 받아 오고,
 * 이 탭이 마지막으로 본 번호보다 새 안 본 수정 요청이 있으면 서랍을 연다. 화면을 처음 열 때는 저절로 열지 않는다. */
(function () {
  'use strict';
  if (typeof window === 'undefined' || window.__FOMS_REQUEST_DRAWER_LIVE_BOUND) return;
  window.__FOMS_REQUEST_DRAWER_LIVE_BOUND = true;

  var TYPES = { DRAWING_REVISION: 1, DRAWING_FACTORY_REQUEST: 1 }; // 영업 · 협력사 · 공장 수정 요청
  var lastId = null; // 이 탭이 마지막으로 본 가장 큰 알림 번호(처음 받아 온 뒤 정한다)
  var bound = null;
  var badgeCount = null;
  var tries = 0;
  var socketAt = 0; // 소켓 신호로 마지막에 받아 온 시각
  var BADGE_SKIP_MS = 2000; // 소켓으로 받아 온 직후 종 숫자 변화는 같은 일이라 또 받아 오지 않는다(반짝임이 지워지는 일을 막는다)

  function api() { return window.FOMSRequestDrawer; }
  function hasRoot() { return !!document.querySelector('[data-dwrd-root]:not([hidden])'); }

  function maxId(items) {
    return (items || []).reduce(function (m, it) { return Math.max(m, Number(it.id) || 0); }, 0);
  }

  // 받아 온 뒤마다 — 새 안 본 수정 요청이 있으면 열고 가장 새 줄을 짚는다
  function onLoaded(e) {
    var A = api(), d = (e && e.detail) || {}, items = d.items || [];
    if (!A) return;
    if (d.reason === 'socket') socketAt = Date.now();
    if (lastId === null) { lastId = maxId(items); if (d.reason !== 'socket') return; }
    var fresh = items.filter(function (it) { return A.isFreshRequest(it, lastId); });
    if (d.reason === 'socket' && !fresh.length) {
      fresh = items.filter(function (it) { return A.isFreshRequest(it, 0); }).slice(0, 1);
    }
    lastId = Math.max(lastId, maxId(items));
    if (!fresh.length) return;
    fresh.sort(function (a, b) { return (Number(b.id) || 0) - (Number(a.id) || 0); });
    if (!A.isOpen()) A.open();
    A.flash(fresh[0].id);
  }

  function pull(reason) {
    var A = api();
    if (A && hasRoot()) A.reload(reason);
  }

  function onNote(data) {
    var type = data && data.notification_type;
    if (!type || !TYPES[type] || !hasRoot()) return;
    socketAt = Date.now();
    pull('socket');
  }

  function bind() {
    var s = window.__appSocket;
    if (!s || s === bound || typeof s.on !== 'function') return !!bound;
    bound = s;
    if (s.__fomsDwrdBound) return true;
    s.__fomsDwrdBound = true;
    s.on('erp_notification', onNote);
    // 처음 붙는 connect 는 화면을 열 때 받아 온 것과 같다 — 끊겼다 다시 붙을 때만 받아 온다(끊긴 사이 놓친 요청)
    var seen = !!s.connected;
    s.on('connect', function () { if (seen) pull('socket-connect'); seen = true; });
    return true;
  }

  // 소켓은 공용 머리가 늦게 만들 수 있다 — 잠깐 동안 다시 붙여 본다(다시 만들어지면 다른 신호 때 새 것에 붙는다)
  function bindSoon() {
    if (bind() || tries >= 20) return;
    tries += 1;
    window.setTimeout(bindSoon, 1500);
  }

  function watchBadge() {
    var B = window.FOMSNotificationBadge;
    if (!B || typeof B.subscribe !== 'function') return;
    B.subscribe('drawing-request-drawer', function (count) {
      var prev = badgeCount;
      badgeCount = count;
      if (prev !== null && prev !== count && Date.now() - socketAt > BADGE_SKIP_MS) pull('badge');
    });
  }

  document.addEventListener('foms:dwrd-loaded', onLoaded);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') { bind(); pull('visible'); }
  });
  document.addEventListener('foms:erp-shell-fragment-swapped', function () { tries = 0; bindSoon(); });

  function start() { bindSoon(); watchBadge(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
