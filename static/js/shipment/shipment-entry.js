/**
 * 출고(시공) 대시보드: 외부 번들을 한꺼번에 받고 순서대로 실행 (프래그먼트 HTML에는 마크업/데이터만 두고 스크립트 이중 실행 방지).
 * 최초 1회만 로드; 셸 탭 전환으로 HTML만 바뀔 때는 각 모듈의 foms:erp-shell-fragment-swapped 리스너가 재초기화.
 *
 * 이 entry 태그는 fragment(dashboard_scripts.html) 안에 있어 탭 스왑마다 재실행될 수 있으나,
 * (1) 번들 로드는 __fomsShipmentBundleLoaded singleton 으로 1회, (2) 스왑 리스너 등록은
 * __fomsShipmentEntryInstalled 가드로 1회만 하여 listener 누적을 막는다.
 * (실측탭 5.8s 사건과 같은 병·같은 처방: fragment 내 다중 <script src> → entry singleton.)
 * 태블릿 도메인 시트(tablet-domain-sheets.js)도 이 CHAIN 이 싣는다 — 파샬에 두면 <script src> 가 2개라
 * 스왑마다 다시 실행되고 perf_scan fragment-multi-script 가 파샬 수정(엔트리 핀 범프)을 막는다.
 * 이 화면 JS 를 온전한 페이지(dashboard.html scripts 블록)에만 두면 셸 스왑 진입에서 죽는다 —
 * 여기 CHAIN 이나 dashboard_main.html 에 둔다(tests/contracts/test_shell_fragment_script_parity.py 가 강제).
 */
(function () {
  var SHIP_JS_V = '20261228a';
  var CHAIN = [
    '/static/js/runtime/save-image.js?v=20261223a',
    '/static/js/shipment/image-export.js?v=' + SHIP_JS_V,
    '/static/js/shipment/dashboard-columns.js?v=' + SHIP_JS_V,
    // 생산 첫 화면(home_body.html) · 작업 시트(sheet.html)와 같은 파일·같은 핀 — 캐시 한 벌을 나눠 쓰고,
    // 여러 화면에서 실려도 모듈 싱글턴(__FOMS_DOMAIN_SHEETS_BOUND)이 두 번째 실행을 막는다.
    // 핀을 올릴 때는 그 두 템플릿과 함께 올린다.
    '/static/js/foms/tablet-domain-sheets.js?v=20270101c',
    // 협력사 희망 시공일 2주 판(설계서 2026-11-04-shipment-partner-request-board).
    '/static/js/shipment/partner-request-board.js?v=20261112a',
    // 같은 주문의 저장을 줄 세우고 판 번호를 맞춘다. 아래 상차지 · 이름판 · 세부 창이 부르니 그보다 먼저 싣는다.
    '/static/js/shipment/ship-save-line.js?v=20261231a',
    // 상차지 고르기 [1][2](PC · 태블릿 · 폰 시트 공용, 설계서 2026-12-07 ship-load) — 문서 위임 싱글턴.
    '/static/js/shipment/ship-item-load.js?v=20270101a',
    // 같은 줄 [두 곳 싣기](값 12) · 태블릿 제품명 펼치기 — ship-item-load.js 의 window.FomsShipLoad 를 나눠 쓴다(그 파일 300줄 래칫으로 뗐다).
    '/static/js/shipment/ship-item-load-both.js?v=20261208c',
    '/static/js/shipment/tablet-ship-expand.js?v=20261208c',
    // 태블릿 가로 위 줄 [협력사 희망 N] — 같은 판을 위에서 내려오는 서랍으로 여닫기(§14.8) — 문서 위임 싱글턴.
    '/static/js/shipment/tablet-prb-drop.js?v=20261112a',
    // 이름판 '별도 시공' 묶음(설계서 2026-12-03-separate-install-count §8.1) — 아래 이름판이 부른다(그 파일 300줄 래칫으로 뗐다).
    '/static/js/shipment/tablet-ship-assign-sep.js?v=20261204a',
    // 이름판 품목마다 고르기 · 태블릿 접힌 줄 펼치기 · 판 자리 잡기(설계서 2026-12-04-per-item-installer §8.2 · §8.3) — 아래 이름판이 부른다.
    '/static/js/shipment/ship-item-workers.js?v=20270102a',
    // 태블릿 가로 하루치 출고표 시공자 칸 이름판(설계서 tablet-production-ui §14.3) — 문서 위임 싱글턴.
    '/static/js/shipment/tablet-ship-assign.js?v=20270101a',
    // 태블릿 가로 왼쪽 '날짜별 남은 자수' 띠 여닫기(열림 기억) — 문서 위임 싱글턴.
    '/static/js/shipment/tablet-ship-capstrip.js?v=20261111a',
    // 태블릿 가로 위 줄 날짜 버튼 띠 넘기기 · 돋보기 · [더보기] 여닫기(§14.10 P14-8) — 문서 위임 싱글턴.
    '/static/js/shipment/tablet-ship-datebar.js?v=20261112c',
    // 태블릿 가로 줄 누름 세부정보 서랍 보조(시간 단추 · AS 탭 기록 불러 붙이기, §14.3 P14-4) — 문서 위임 싱글턴.
    '/static/js/shipment/tablet-ship-sheet.js?v=20261111a',
    // PC(마우스) 표 줄 누름 세부 창(설계서 2026-11-23-pc-shipment-card-table §4.2) — 문서 위임 싱글턴. 시간 단추는 위 파일이 맡는다.
    // 세부 창 품목 [별도 시공] 켜기(ship-sep-items.js)는 걷어냈다(제품별 시공자 §8.4).
    '/static/js/shipment/pc-ship-sheet.js?v=20270101a',
    // 폰 출고 새 화면(③ 하루 출고표) 줄 누름 세부 창 · [도면 n장] · [다른 날](설계서 2026-12-03-mobile-shipment-my-schedule §5) — 문서 위임 싱글턴.
    // 스위치를 켠 사람의 폰 조각에만 [data-ship-ph] 가 있어 그 밖 화면에서는 하는 일이 없다.
    '/static/js/shipment/phone-ship-sheet.js?v=20270101a',
    // 출고 패킹 서랍(카드 [data-foms-packing-trigger]) — 예전엔 온전한 페이지(dashboard.html scripts 블록)만 실어
    // 다른 탭에서 셸 스왑으로 들어오면 단추가 죽었다(2026-11-18). 시공 탭 '출발 전 자재 확인'
    // (construction/partials/dashboard_body.html)과 같은 파일 · 같은 핀 — 둘 다 실려도 __FOMS_PACKING_BOUND 가 두 번째 실행을 막는다.
    '/static/js/shipment/foms-packing.js?v=20270101d'
  ];

  // 파일마다 로드 Promise 를 기억한다. 실패 뒤 다시 부를 때 이미 실행됐거나 받는 중인
  // 파일은 또 넣지 않는다 — 같은 파일이 두 번 실행되면 전역 리스너가 겹친다.
  var loads = window.__fomsShipmentChainLoads || (window.__fomsShipmentChainLoads = {});

  function loadScript(src) {
    if (loads[src]) {
      return loads[src];
    }
    loads[src] = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = src;
      // async=false: 한꺼번에 넣어도 실행은 넣은 순서대로(다운로드만 병렬).
      s.async = false;
      s.onload = function () { resolve(); };
      s.onerror = function () {
        delete loads[src];
        if (s.parentNode) { s.parentNode.removeChild(s); }
        reject(new Error('Failed to load ' + src));
      };
      document.head.appendChild(s);
    });
    return loads[src];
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
    // 하나씩 기다리며 넣으면 파일 수만큼 왕복이 줄 선다.
    // 한꺼번에 넣고 전부 끝나기를 기다린다. 실행 순서는 async=false 가 지킨다.
    window.__fomsShipmentBundlePromise = Promise.all(CHAIN.map(loadScript)).then(function () {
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
