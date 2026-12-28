/** 마우스를 올리거나 초점이 간 메뉴의 화면을 미리 받는다. */
import { buildFragmentFetchUrl, cacheKeyForUrl, isG1A } from './paths';

const prefetched: Record<string, boolean> = Object.create(null);
export const warmCache: Record<string, string> = Object.create(null);

let hoverTimer: ReturnType<typeof setTimeout> | null = null;

const HOVER_MS = 180;

export function prefetchOnce(absPath: string): void {
  if (!absPath || prefetched[absPath]) {
    return;
  }
  prefetched[absPath] = true;
  const link = document.createElement('link');
  link.rel = 'prefetch';
  link.href = absPath;
  document.head.appendChild(link);
}

function warmFragmentFetch(href: string): void {
  if (!isG1A(href)) {
    return;
  }
  const key = cacheKeyForUrl(href);
  if (warmCache[key]) {
    return;
  }
  const url = buildFragmentFetchUrl(href);
  fetch(url, {
    credentials: 'same-origin',
    headers: { 'X-FOMS-GNAV': '1' },
  })
    .then(function (res) {
      if (!res.ok) {
        return;
      }
      if (res.headers.get('X-FOMS-GNAV-FRAGMENT') !== '1') {
        return;
      }
      return res.text();
    })
    .then(function (text) {
      if (text) {
        warmCache[key] = text;
      }
    })
    .catch(function () {
      /* 미리 받기는 실패해도 누르면 다시 받는다 */
    });
}

export function scheduleWarm(href: string): void {
  if (hoverTimer) {
    clearTimeout(hoverTimer);
  }
  hoverTimer = setTimeout(function () {
    hoverTimer = null;
    warmFragmentFetch(href);
  }, HOVER_MS);
}
