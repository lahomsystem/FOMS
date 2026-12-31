/**
 * 출고(시공) 대시보드: 외부 번들을 한꺼번에 받고 순서대로 실행 (프래그먼트 HTML에는 마크업/데이터만 두고 스크립트 이중 실행 방지).
 * 최초 1회만 로드; 셸 탭 전환으로 HTML만 바뀔 때는 각 모듈의 foms:erp-shell-fragment-swapped 리스너가 재초기화.
 *
 * 이 entry 태그는 fragment(dashboard_scripts.html) 안에 있어 탭 스왑마다 재실행될 수 있으나,
 * (1) 번들 로드는 __fomsShipmentBundleLoaded singleton 으로 1회, (2) 스왑 리스너 등록은
 * __fomsShipmentEntryInstalled 가드로 1회만 하여 listener 누적을 막는다.
 * (실측탭 5.8s 사건과 같은 병·같은 처방: fragment 내 다중 <script src> → entry singleton.)
 * 태블릿 도메인 시트(tablet-domain-sheets.js)도 목록(js_chains/shipment-entry.html)으로 싣는다 — 파샬에
 * <script src> 로 두면 2개가 되어 스왑마다 다시 실행되고, perf_scan fragment-multi-script 가 그 파샬을 막는다.
 * 이 화면 JS 를 온전한 페이지(dashboard.html scripts 블록)에만 두면 셸 스왑 진입에서 죽는다 —
 * 그 목록이나 dashboard_main.html 에 둔다(tests/contracts/test_shell_fragment_script_parity.py 가 강제).
 */
(function () {
  // 싣는 파일 목록의 정본은 templates/partials/shared/js_chains/shipment-entry.html 이다(주소는 서버가 파일 내용에서 만든다).
  // 예비 목록. 배포 전에 받아 둔 화면 조각에는 위 목록이 없다 — 그 조각이 배포 뒤에 열려도 단추가 듣게 이것으로 싣는다.
  // 파일과 차례는 위 목록과 같다(tests/performance/test_entry_chain_parallel_contract.py 가 견준다).
  var SPARE = [
    'js/runtime/save-image.js',
    'js/shipment/image-export.js',
    'js/shipment/dashboard-columns.js',
    'js/foms/tablet-domain-sheets.js',
    'js/shipment/partner-request-board.js',
    'js/shipment/ship-save-line.js',
    'js/shipment/ship-item-load.js',
    'js/shipment/ship-item-load-both.js',
    'js/shipment/tablet-ship-expand.js',
    'js/shipment/tablet-prb-drop.js',
    'js/shipment/tablet-ship-assign-sep.js',
    'js/shipment/ship-item-workers.js',
    'js/shipment/tablet-ship-assign.js',
    'js/shipment/tablet-ship-capstrip.js',
    'js/shipment/tablet-ship-datebar.js',
    'js/shipment/tablet-ship-sheet.js',
    'js/shipment/pc-ship-sheet.js',
    'js/shipment/phone-ship-sheet.js',
    'js/shipment/foms-packing.js'
  ];

  function chainUrls() {
    var holder = document.getElementById('foms-chain-shipment-entry');
    var raw = holder ? (holder.getAttribute('data-urls') || '').trim() : '';
    if (raw) { return raw.split(/\s+/); }
    console.warn('[shipment-entry] 목록 조각이 없어 예비 목록으로 싣습니다.');
    return SPARE.map(function (path) { return '/static/' + path; });
  }

  // 파일마다 로드 Promise 를 기억한다. 실패 뒤 다시 부를 때 이미 실행됐거나 받는 중인
  // 파일은 또 넣지 않는다 — 같은 파일이 두 번 실행되면 전역 리스너가 겹친다.
  // 기억하는 이름은 ?v= 앞 경로다 — 배포가 끼어 버전이 바뀌어도 같은 파일로 안다.
  var loads = window.__fomsShipmentChainLoads || (window.__fomsShipmentChainLoads = {});

  function loadScript(src) {
    var path = src.split('?')[0];
    if (loads[path]) {
      return loads[path];
    }
    loads[path] = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = src;
      // async=false: 한꺼번에 넣어도 실행은 넣은 순서대로(다운로드만 병렬).
      s.async = false;
      s.onload = function () { resolve(); };
      s.onerror = function () {
        delete loads[path];
        if (s.parentNode) { s.parentNode.removeChild(s); }
        reject(new Error('Failed to load ' + src));
      };
      document.head.appendChild(s);
    });
    return loads[path];
  }

  function hasShipmentRoot() {
    return !!(
      document.getElementById('shipment-dashboard-table') ||
      document.querySelector('.shipment-table') ||
      document.getElementById('btn-export-image')
    );
  }

  function ensureBundle() {
    if (window.__fomsShipmentBundleLoaded) {
      return Promise.resolve();
    }
    if (window.__fomsShipmentBundlePromise) {
      return window.__fomsShipmentBundlePromise;
    }
    if (!hasShipmentRoot()) {
      return Promise.resolve();
    }
    var urls = chainUrls();
    // 하나씩 기다리며 넣으면 파일 수만큼 왕복이 줄 선다.
    // 한꺼번에 넣고 전부 끝나기를 기다린다. 실행 순서는 async=false 가 지킨다.
    window.__fomsShipmentBundlePromise = Promise.all(urls.map(loadScript)).then(function () {
      window.__fomsShipmentBundleLoaded = true;
      window.__fomsShipmentBundlePromise = null;
    }).catch(function (err) {
      window.__fomsShipmentBundlePromise = null;
      console.error('[shipment-entry]', err);
      throw err;
    });
    return window.__fomsShipmentBundlePromise;
  }

  function kick() {
    ensureBundle();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', kick);
  } else {
    kick();
  }

  if (!window.__fomsShipmentEntryInstalled) {
    window.__fomsShipmentEntryInstalled = true;
    document.addEventListener('foms:erp-shell-fragment-swapped', kick);
  }
})();
