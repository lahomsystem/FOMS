/** 위 메뉴가 누른 주소를 가려내고 조각 주소와 캐시 열쇠를 만든다. */

function normalizePathname(pathname: string): string {
  if (!pathname || pathname === '') {
    return '/';
  }
  return pathname;
}

/** 본문만 갈아 끼우는 화면은 주문 목록과 휴지통 둘뿐이다. */
function isG1APath(pathname: string): boolean {
  const p = normalizePathname(pathname);
  return p === '/' || p === '/trash';
}

export function isG1A(href: string): boolean {
  try {
    const u = new URL(href, window.location.href);
    if (u.origin !== window.location.origin) {
      return false;
    }
    return isG1APath(u.pathname);
  } catch (e) {
    return false;
  }
}

export function cacheKeyForUrl(href: string): string {
  const u = new URL(href, window.location.href);
  u.hash = '';
  const path = normalizePathname(u.pathname);
  const params = new URLSearchParams(u.search);
  params.delete('view');
  const keys = Array.from(params.keys()).sort();
  const parts = keys.map(function (k) {
    return encodeURIComponent(k) + '=' + encodeURIComponent(params.get(k) || '');
  });
  const qs = parts.join('&');
  return path + (qs ? '?' + qs : '');
}

export function buildFragmentFetchUrl(href: string): string {
  const u = new URL(href, window.location.href);
  u.searchParams.set('view', 'nav-fragment');
  return u.toString();
}

export function stripTitleTags(html: string): string {
  return html.replace(/<title\b[^>]*>[\s\S]*?<\/title>/gi, '');
}

export function normalizePath(href: string): string | null {
  try {
    const u = new URL(href, window.location.href);
    if (u.origin !== window.location.origin) {
      return null;
    }
    return u.pathname + u.search + u.hash;
  } catch (e) {
    return null;
  }
}

export function isSameOriginDocumentHref(href: string): boolean {
  try {
    const u = new URL(href, window.location.href);
    if (u.origin !== window.location.origin) {
      return false;
    }
    return u.protocol === 'http:' || u.protocol === 'https:';
  } catch (e) {
    return false;
  }
}
