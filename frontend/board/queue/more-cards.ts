/** 휴대폰 주문 목록을 끝까지 내리면 다음 쪽 카드를 이어 붙인다. */

export function watchListEnd() {
  const root = document.querySelector<HTMLElement>('[data-foms-mobile-queue-scroll]');
  if (!root || root.dataset.fomsScrollBound === '1') {
    return;
  }
  const sentinel = root.querySelector('[data-foms-mobile-queue-sentinel]');
  if (!sentinel) {
    return;
  }
  let nextPage = parseInt(root.dataset.nextPage || '0', 10);
  let totalPages = parseInt(root.dataset.totalPages || '0', 10);
  if (!nextPage || nextPage > totalPages) {
    return;
  }

  root.dataset.fomsScrollBound = '1';
  let loading = false;

  var observer = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting || loading) {
          return;
        }
        // nextPage 0(또는 NaN) = 더 이상 페이지 없음 → page=0 재요청(서버 1로 클램프 → 중복 append) 방지.
        if (!nextPage || nextPage > totalPages) {
          observer.disconnect();
          return;
        }
        loading = true;
        const url = new URL(window.location.href);
        url.searchParams.set('page', String(nextPage));
        url.searchParams.set('mobile_chunk', '1');
        fetch(url.toString(), {
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
          credentials: 'same-origin',
        })
          .then(function (res) {
            return res.text();
          })
          .then(function (html) {
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');
            let chunk = doc.querySelector('[data-foms-mobile-queue-chunk]');
            if (!chunk && html.indexOf('data-foms-mobile-queue-chunk') !== -1) {
              const wrap = document.createElement('div');
              wrap.innerHTML = html.trim();
              chunk = wrap.querySelector('[data-foms-mobile-queue-chunk]');
            }
            const list = root.querySelector('[data-foms-mobile-queue-list]');
            if (chunk && list) {
              list.insertAdjacentHTML('beforeend', chunk.innerHTML);
            }
            const fresh = doc.querySelector<HTMLElement>('[data-foms-mobile-queue-scroll]');
            if (!fresh && chunk) {
              nextPage = parseInt(chunk.getAttribute('data-next-page') || '0', 10);
              totalPages = parseInt(chunk.getAttribute('data-total-pages') || String(totalPages), 10);
              root.dataset.nextPage = String(nextPage);
              root.dataset.totalPages = String(totalPages);
              var indicator = root.querySelector('[data-foms-mobile-queue-page]');
              if (indicator && chunk.getAttribute('data-page-label')) {
                indicator.textContent = chunk.getAttribute('data-page-label');
              }
            } else if (!fresh && nextPage <= totalPages) {
              nextPage += 1;
              root.dataset.nextPage = String(Math.min(nextPage, totalPages + 1));
            } else if (fresh) {
              nextPage = parseInt(fresh.dataset.nextPage || '0', 10);
              totalPages = parseInt(fresh.dataset.totalPages || '0', 10);
              root.dataset.nextPage = String(nextPage);
              root.dataset.totalPages = String(totalPages);
            } else {
              nextPage = totalPages + 1;
            }
            var indicator = root.querySelector('[data-foms-mobile-queue-page]');
            if (indicator && fresh) {
              indicator.textContent = fresh.dataset.pageLabel || indicator.textContent;
            }
          })
          .catch(function (err) {
            console.error('[foms-mobile-queue-scroll]', err);
          })
          .finally(function () {
            loading = false;
          });
      });
    },
    { rootMargin: '120px' }
  );
  observer.observe(sentinel);
}
