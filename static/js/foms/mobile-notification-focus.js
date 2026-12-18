/**
 * 알림을 눌러 대시보드로 들어왔을 때(주소에 ?open_notif=<알림 번호>) 종 목록을 펼치고 그 줄을 짚어 준다.
 *
 * - 주문이 걸리지 않은 공지 알림은 눌러도 보여 줄 화면이 없어 대시보드만 열렸다. 이제 종 목록이 펼쳐지고
 *   그 알림 줄이 화면 안으로 스크롤되어 색이 들어간 테두리로 표시된다(PC · 폰 같은 목록).
 * - 목록은 mobile-notification.js 가 그린다. 다 그리면 'foms:notif-list-rendered' 를 알리고, 여기서 줄을 찾는다.
 *   첫 쪽(30건)에 그 줄이 없으면 목록만 펼친 채 둔다.
 * - 처리가 끝나면 history.replaceState 로 open_notif 를 주소에서 지워 새로 고침 때 다시 열리지 않게 한다.
 * - 표시 모양은 foms-notification-center.css 의 .is-focus-target (JS 로 style 을 넣지 않는다).
 * - 셸 조각이 바뀔 때 재실행돼도 안전하도록 window.__*_BOUND 싱글턴 가드(성능 가드 G4).
 */
(function () {
  'use strict';
  if (window.__FOMS_NOTIF_FOCUS_BOUND) return;
  window.__FOMS_NOTIF_FOCUS_BOUND = true;

  var PARAM = 'open_notif';
  var FOCUS_CLASS = 'is-focus-target';
  var SHEET_ID = 'erp-mobile-notification-sheet';
  var OPEN_RETRY_MS = 200;
  var OPEN_RETRY_MAX = 25;      // 약 5초 — 시트나 부트스트랩이 안 뜨는 화면에서는 포기한다
  var LIST_WAIT_MS = 8000;      // 목록을 못 불러와도 주소는 정리한다
  var REMARK_MS = 4000;         // 짚은 뒤 다시 그려져도 다시 짚는 시간
  var pendingId = null;
  var marked = false;
  var listTimer = null;

  function readTargetId() {
    var raw = '';
    try {
      raw = new URLSearchParams(window.location.search || '').get(PARAM) || '';
    } catch (err) {
      return null;
    }
    // 양의 정수(자릿수 제한)만 받는다 — 선택자에 그대로 쓰므로 숫자 외에는 버린다.
    return /^[1-9][0-9]{0,9}$/.test(raw) ? raw : null;
  }

  function cleanUrl() {
    try {
      var url = new URL(window.location.href, window.location.origin || undefined);
      if (!url.searchParams.has(PARAM)) return;
      url.searchParams.delete(PARAM);
      var next = url.pathname + (url.search || '') + (url.hash || '');
      window.history.replaceState(window.history.state, '', next);
    } catch (err) { /* 주소 정리 실패는 화면 동작을 막지 않는다 */ }
  }

  function finish() {
    pendingId = null;
    if (listTimer) {
      window.clearTimeout(listTimer);
      listTimer = null;
    }
    cleanUrl();
  }

  function markRow(id) {
    var row = document.querySelector('[data-foms-notif-row][data-foms-notif-id="' + id + '"]');
    if (!row) return false;
    row.classList.add(FOCUS_CLASS);
    var scroll = function () {
      if (typeof row.scrollIntoView === 'function') {
        row.scrollIntoView({ block: 'center', behavior: 'smooth' });
      }
    };
    scroll();
    // 시트가 올라오는 동안 위치가 바뀌므로 한 번 더 맞춘다.
    window.setTimeout(scroll, 400);
    return true;
  }

  // 시트를 열면 목록이 잇달아 두 번 그려질 수 있다(스테이징 실측 0.5~1.5초 간격) — 처음 짚은 뒤에도
  // REMARK_MS 동안은 다시 그려질 때마다 다시 짚는다. 주소는 처음 짚을 때 바로 정리한다.
  function onListRendered() {
    if (!pendingId) return;
    if (!markRow(pendingId)) {
      // 첫 쪽에 그 줄이 없다 — 주소만 정리하고, 다음 그리기에서 나타나면 그때 짚는다(LIST_WAIT_MS 까지).
      cleanUrl();
      return;
    }
    if (marked) return;
    marked = true;
    cleanUrl();
    if (listTimer) window.clearTimeout(listTimer);
    listTimer = window.setTimeout(finish, REMARK_MS);
  }

  function canOpen() {
    return !!(window.FOMSNotificationCenter
      && typeof window.FOMSNotificationCenter.open === 'function'
      && window.bootstrap && window.bootstrap.Offcanvas
      && document.getElementById(SHEET_ID));
  }

  function openWhenReady(tries) {
    if (!pendingId) return;
    if (canOpen()) {
      listTimer = window.setTimeout(finish, LIST_WAIT_MS);
      window.FOMSNotificationCenter.open();
      return;
    }
    if (tries >= OPEN_RETRY_MAX) {
      finish();
      return;
    }
    window.setTimeout(function () { openWhenReady(tries + 1); }, OPEN_RETRY_MS);
  }

  function start() {
    var id = readTargetId();
    if (!id || pendingId) return;
    pendingId = id;
    marked = false;
    openWhenReady(0);
  }

  document.addEventListener('foms:notif-list-rendered', onListRendered);
  // 셸 탭 전환으로 주소가 open_notif 와 함께 들어와도 같게 처리한다.
  document.addEventListener('foms:main-content-swapped', start);

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
