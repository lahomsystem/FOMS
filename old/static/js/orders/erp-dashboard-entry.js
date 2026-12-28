/**
 * ERP 프로세스 대시보드: 외부 번들을 한꺼번에 받고 순서대로 실행 (프래그먼트 HTML에는 마크업/데이터만 두고 스크립트 이중 실행 방지).
 * 최초 1회만 로드; 셸 탭 전환으로 HTML만 바뀔 때는 erp-shell + detail-dom의 foms:erp-shell-fragment-swapped 가 초기화.
 */
(function () {
  // 싣는 파일 목록의 정본은 templates/partials/shared/js_chains/erp-dashboard-entry.html 이다(주소는 서버가 파일 내용에서 만든다).
  function chainUrls() {
    var holder = document.getElementById('foms-chain-erp-dashboard-entry');
    var raw = holder ? (holder.getAttribute('data-urls') || '').trim() : '';
    return raw ? raw.split(/\s+/) : [];
  }

  // 파일마다 로드 Promise 를 기억한다. 실패 뒤 다시 부를 때 이미 실행됐거나 받는 중인
  // 파일은 또 넣지 않는다 — 같은 파일이 두 번 실행되면 전역 리스너가 겹친다.
  // 기억하는 이름은 ?v= 앞 경로다 — 배포가 끼어 버전이 바뀌어도 같은 파일로 안다.
  var loads = window.__fomsErpDashboardChainLoads || (window.__fomsErpDashboardChainLoads = {});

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

  function hasDashboardRoot() {
    return !!(document.querySelector('#main-content .erp-dashboard') || document.querySelector('.erp-dashboard'));
  }

  function ensureBundle() {
    if (window.__fomsErpDashboardBundleLoaded) {
      return Promise.resolve();
    }
    if (window.__fomsErpDashboardBundlePromise) {
      return window.__fomsErpDashboardBundlePromise;
    }
    if (!hasDashboardRoot()) {
      return Promise.resolve();
    }
    var urls = chainUrls();
    if (!urls.length) {
      // 목록 조각이 빠진 화면이다. 다 실은 것으로 치지 않고, 화면이 다시 바뀔 때 또 읽는다.
      console.error('[erp-dashboard-entry] 싣는 파일 목록이 없습니다: #foms-chain-erp-dashboard-entry');
      return Promise.resolve();
    }
    // 하나씩 기다리며 넣으면 파일 수만큼 왕복이 줄 선다(스테이징 콜드 9개 약 1.0초).
    // 한꺼번에 넣고 전부 끝나기를 기다린다. 실행 순서는 async=false 가 지킨다.
    window.__fomsErpDashboardBundlePromise = Promise.all(urls.map(loadScript)).then(function () {
      window.__fomsErpDashboardBundleLoaded = true;
      window.__fomsErpDashboardBundlePromise = null;
    }).catch(function (err) {
      window.__fomsErpDashboardBundlePromise = null;
      console.error('[erp-dashboard-entry]', err);
      throw err;
    });
    return window.__fomsErpDashboardBundlePromise;
  }

  function kick() {
    ensureBundle();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', kick);
  } else {
    kick();
  }
  document.addEventListener('foms:erp-shell-fragment-swapped', kick);
})();
