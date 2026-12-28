/** 주문 목록과 휴지통은 본문만 갈아 끼운다. 뒤로 가기와 스크롤 자리도 여기서 맞춘다. */
import { endNavLoading } from './loading';
import { buildFragmentFetchUrl, cacheKeyForUrl, stripTitleTags } from './paths';
import { warmCache } from './warm';

// 본문을 갈아 끼운 적이 있는가. 뒤로 가기에서 새로 읽을지 가를 때 본다.
let didSwapMain = false;
const scrollMem: Record<string, number> = Object.create(null);

function activateScriptsIn(container: Element | null): void {
  if (!container) {
    return;
  }
  const scripts = container.querySelectorAll('script');
  for (let i = 0; i < scripts.length; i++) {
    const old = scripts[i]!;
    const s = document.createElement('script');
    if (old.id) {
      s.id = old.id;
    }
    if (old.type) {
      s.type = old.type;
    }
    if (old.nonce) {
      s.nonce = old.nonce;
    }
    if (old.src) {
      s.src = old.src;
      s.async = old.async;
      s.defer = old.defer;
      if (old.crossOrigin) {
        s.crossOrigin = old.crossOrigin;
      }
      if (old.integrity) {
        s.integrity = old.integrity;
      }
    } else {
      s.textContent = old.textContent;
    }
    old.parentNode!.replaceChild(s, old);
  }
}

function swapMainFromHtml(html: string): void {
  const main = document.querySelector('#main-content');
  if (!main) {
    throw new Error('missing #main-content');
  }
  didSwapMain = true;
  main.innerHTML = stripTitleTags(html);
  activateScriptsIn(main);
}

/** 화면 조각을 받는다. 조각이 아닌 답이면 실패로 친다. */
function fetchFragment(href: string): Promise<string> {
  return fetch(buildFragmentFetchUrl(href), {
    credentials: 'same-origin',
    headers: { 'X-FOMS-GNAV': '1' },
  }).then(function (res) {
    if (!res.ok) {
      throw new Error('fragment HTTP ' + res.status);
    }
    if (res.headers.get('X-FOMS-GNAV-FRAGMENT') !== '1') {
      throw new Error('not a gnav fragment');
    }
    return res.text();
  });
}

export function navigateG1A(href: string, a: HTMLAnchorElement): void {
  const key = cacheKeyForUrl(href);
  const fromKey = cacheKeyForUrl(window.location.href);
  scrollMem[fromKey] = window.scrollY;

  const cached = warmCache[key];
  const p = cached ? Promise.resolve(cached) : fetchFragment(href);

  p.then(function (html) {
    if (html) {
      warmCache[key] = html;
    }
    swapMainFromHtml(html);
    if (history && history.pushState) {
      history.pushState({ gnav: true, gnavKey: key }, '', href);
    } else {
      window.location.href = href;
      return;
    }
    const y = scrollMem[key];
    if (typeof y === 'number') {
      window.requestAnimationFrame(function () {
        window.scrollTo(0, y);
      });
    } else {
      window.scrollTo(0, 0);
    }
    window.requestAnimationFrame(endNavLoading);
  }).catch(function () {
    window.location.href = a.href;
  });
}

function applyFragmentAndScroll(key: string): boolean {
  const html = warmCache[key];
  if (!html) {
    return false;
  }
  swapMainFromHtml(html);
  const y = scrollMem[key];
  if (typeof y === 'number') {
    window.requestAnimationFrame(function () {
      window.scrollTo(0, y);
    });
  } else {
    window.scrollTo(0, 0);
  }
  return true;
}

export function onPopState(ev: PopStateEvent): void {
  const st = ev.state;
  if (!st || !st.gnav || !st.gnavKey) {
    // 새로 읽는 것은 본문을 갈아 끼운 적이 있을 때만 옳다. 갈아 끼운 적이 없으면 그 방문 기록은
    // 다른 화면이 만든 것이라(네이버 작업대의 부분 갱신), 새로 읽으면 그 화면의 뒤로 가기가 깨진다.
    if (!didSwapMain) {
      return;
    }
    window.location.reload();
    return;
  }
  const key = st.gnavKey;
  if (applyFragmentAndScroll(key)) {
    return;
  }
  fetchFragment(window.location.href)
    .then(function (text) {
      warmCache[key] = text;
      applyFragmentAndScroll(key);
    })
    .catch(function () {
      window.location.reload();
    });
}
