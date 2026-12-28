/**
 * 정산 대시보드 — 열린 탭을 주소(`?tab=<탭 이름>`)에 담는다.
 *
 * F5 로 새로 읽거나 다른 화면에 갔다가 돌아와도 같은 탭이 다시 뜨게 한다. 요약 탭은 기본이라 주소에 남기지 않는다.
 * - 마운트 뒤 주소의 tab 값에 해당하는 탭 단추를 눌러 준다(탭 상태의 정본은 dashboard.js 가 쥐고 있어 그쪽 길을 그대로 탄다).
 * - 탭이 바뀌면(루트 속성 data-settlement-active-tab 관찰) history.replaceState 로 tab 값만 맞춘다. 다른 쿼리는 지우지 않는다.
 * - 설치 시공비 탭 안의 상태(ip_*)는 installer-pay-url.js 가 맡는다.
 * - 전역 리스너는 프래그먼트 스왑 재마운트용 3개를 싱글톤 뒤에서 한 번만 단다.
 */
(function () {
  'use strict';

  var ROOT_SELECTOR = '[data-foms-settlement-dashboard]';
  var DEFAULT_TAB = 'summary';
  var WAIT_MS = 50, MAX_TRIES = 40;   // dashboard.js 마운트를 최대 2초 기다린다

  function writeTab(root, path) {
    if (!root.isConnected || window.location.pathname !== path) return;   // 다른 화면으로 옮겨 갔으면 쓰지 않는다
    var tab = root.getAttribute('data-settlement-active-tab') || DEFAULT_TAB;
    var params = new URLSearchParams(window.location.search);
    if (tab === DEFAULT_TAB) params.delete('tab'); else params.set('tab', tab);
    var qs = params.toString();
    var next = window.location.pathname + (qs ? '?' + qs : '') + window.location.hash;
    if (next !== window.location.pathname + window.location.search + window.location.hash) {
      window.history.replaceState(window.history.state, '', next);
    }
  }

  function openWanted(root) {
    var want = new URLSearchParams(window.location.search).get('tab');
    if (!want || want === DEFAULT_TAB) return;
    var btn = Array.prototype.find.call(root.querySelectorAll('[data-settlement-tab]'), function (b) {
      return b.getAttribute('data-settlement-tab') === want;
    });
    if (btn && !btn.hidden && !btn.disabled) btn.click();
  }

  function attach(root, tries) {
    if (root.dataset.settlementUrlBound === '1') return;
    if (root.dataset.settlementMounted !== '1') {   // dashboard.js 가 아직 안 붙었으면 잠깐 기다린다
      if (tries < MAX_TRIES) window.setTimeout(function () { attach(root, tries + 1); }, WAIT_MS);
      return;
    }
    root.dataset.settlementUrlBound = '1';
    var path = window.location.pathname;
    openWanted(root);
    if (typeof MutationObserver === 'function') {
      new MutationObserver(function () { writeTab(root, path); })
        .observe(root, { attributes: true, attributeFilter: ['data-settlement-active-tab'] });
    }
  }

  function mountAll() {
    document.querySelectorAll(ROOT_SELECTOR).forEach(function (root) { attach(root, 0); });
  }

  if (!window.__FOMS_SETTLEMENT_URL_STATE_BOUND) {
    window.__FOMS_SETTLEMENT_URL_STATE_BOUND = true;
    document.addEventListener('foms:main-content-swapped', mountAll);
    document.addEventListener('foms:erp-shell-fragment-swapped', mountAll);
    document.addEventListener('DOMContentLoaded', mountAll);
  }
  mountAll();
})();
