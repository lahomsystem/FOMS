/** 휴대폰 주문 목록을 끝까지 내리면 다음 쪽 카드를 이어 붙인다. */

interface CardList {
  root: HTMLElement;
  /** 다음에 받을 쪽. 0 이면 더 받을 것이 없다. */
  nextPage: number;
  totalPages: number;
  loading: boolean;
}

function pageNumber(text: string | null | undefined): number {
  return parseInt(text || '0', 10);
}

/** 다음 쪽이 없는데 0쪽을 달라고 하면 서버가 1쪽을 주어 같은 카드가 두 번 붙는다. */
function isFinished({ nextPage, totalPages }: CardList): boolean {
  return !nextPage || nextPage > totalPages;
}

async function fetchPage(page: number): Promise<string> {
  const url = new URL(window.location.href);
  url.searchParams.set('page', String(page));
  url.searchParams.set('mobile_chunk', '1');
  const response = await fetch(url.toString(), {
    headers: { 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
  });
  return response.text();
}

function findChunk(doc: Document, html: string): Element | null {
  const chunk = doc.querySelector('[data-foms-mobile-queue-chunk]');
  if (chunk || html.indexOf('data-foms-mobile-queue-chunk') === -1) {
    return chunk;
  }
  const wrap = document.createElement('div');
  wrap.innerHTML = html.trim();
  return wrap.querySelector('[data-foms-mobile-queue-chunk]');
}

/** 어디까지 받았는지 화면에도 적는다. */
function turnTo(list: CardList, nextPage: number, totalPages: number, label: string | null | undefined): void {
  list.nextPage = nextPage;
  list.totalPages = totalPages;
  list.root.dataset.nextPage = String(nextPage);
  list.root.dataset.totalPages = String(totalPages);
  const indicator = list.root.querySelector('[data-foms-mobile-queue-page]');
  if (indicator && label) {
    indicator.textContent = label;
  }
}

/** 받은 글에 쪽 번호가 없을 때 한 쪽 넘긴다. */
function turnOnePage(list: CardList): void {
  if (list.nextPage <= list.totalPages) {
    list.nextPage += 1;
    list.root.dataset.nextPage = String(Math.min(list.nextPage, list.totalPages + 1));
  } else {
    list.nextPage = list.totalPages + 1;
  }
}

function appendCards(list: CardList, html: string): void {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const chunk = findChunk(doc, html);
  const cards = list.root.querySelector('[data-foms-mobile-queue-list]');
  if (chunk && cards) {
    cards.insertAdjacentHTML('beforeend', chunk.innerHTML);
  }
  const whole = doc.querySelector<HTMLElement>('[data-foms-mobile-queue-scroll]');
  if (whole) {
    const { nextPage, totalPages, pageLabel } = whole.dataset;
    turnTo(list, pageNumber(nextPage), pageNumber(totalPages), pageLabel);
  } else if (chunk) {
    const totalPages = chunk.getAttribute('data-total-pages') || String(list.totalPages);
    turnTo(list, pageNumber(chunk.getAttribute('data-next-page')), pageNumber(totalPages), chunk.getAttribute('data-page-label'));
  } else {
    turnOnePage(list);
  }
}

async function loadMore(list: CardList): Promise<void> {
  list.loading = true;
  try {
    appendCards(list, await fetchPage(list.nextPage));
  } catch (err) {
    console.error('[foms-mobile-queue-scroll]', err);
  } finally {
    list.loading = false;
  }
}

export function watchListEnd(): void {
  const root = document.querySelector<HTMLElement>('[data-foms-mobile-queue-scroll]');
  if (!root || root.dataset.fomsScrollBound === '1') {
    return;
  }
  const sentinel = root.querySelector('[data-foms-mobile-queue-sentinel]');
  const list: CardList = {
    root,
    nextPage: pageNumber(root.dataset.nextPage),
    totalPages: pageNumber(root.dataset.totalPages),
    loading: false,
  };
  if (!sentinel || isFinished(list)) {
    return;
  }

  root.dataset.fomsScrollBound = '1';
  const observer = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting || list.loading) {
          return;
        }
        if (isFinished(list)) {
          observer.disconnect();
          return;
        }
        void loadMore(list);
      });
    },
    { rootMargin: '120px' }
  );
  observer.observe(sentinel);
}
