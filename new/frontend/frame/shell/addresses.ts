/** 셸이 다루는 화면 주소와, 받아 둔 조각을 찾는 열쇠. */

/** 위 메뉴의 아홉 화면. 메뉴에 놓인 차례와 같다. */
export const PRIMARY_NAV_PATHS = [
  '/erp/dashboard',
  '/erp/measurement',
  '/erp/drawing-workbench',
  '/erp/production/home',
  '/erp/shipment',
  '/erp/as',
  '/erp/construction/dashboard',
  '/erp/completion',
  '/erp/history/',
];

/** 서버가 본문 조각만 따로 내주는 화면. 지금은 위 메뉴의 아홉 화면과 같다. */
export const FRAGMENT_READY_PATHS = [...PRIMARY_NAV_PATHS];

export const PRODUCTION_HOME_PATH = '/erp/production/home';

/** 다른 직원이나 다른 기기가 자주 바꾸는 화면. 받아 둔 조각을 짧게만 쓴다. */
export const FRESH_TTL_PATHS = ['/erp/dashboard', '/erp/measurement', PRODUCTION_HOME_PATH];

/** 조각만 달라고 서버에 알리는 쿼리 이름. 화면이 스스로 쓰는 `view` 와 겹치지 않게 따로 둔다. */
export const SHELL_FRAGMENT_PARAM = 'foms_shell';

/** `view` 에 이 값이 섞여 오면 화면이 고른 값이 아니라 조각을 달라는 옛 표식이다. */
const SHELL_VIEW_MODES = ['fragment', 'critical', 'heavy'];

export function pathOnly(url: string): string {
  try {
    return new URL(url, window.location.origin).pathname;
  } catch {
    return ''; // 주소로 읽을 수 없는 글은 어느 화면도 아니다.
  }
}

/** 조각을 달라는 표식만 뺀다. 화면이 고른 `view=queue` 같은 값은 남긴다. */
export function stripShellMarkers(url: URL): URL {
  url.searchParams.delete(SHELL_FRAGMENT_PARAM);
  const views = url.searchParams.getAll('view');
  const kept = views.filter((view) => !SHELL_VIEW_MODES.includes(view));
  if (kept.length !== views.length) {
    url.searchParams.delete('view');
    kept.forEach((view) => url.searchParams.append('view', view));
  }
  return url;
}

export function shellUrl(url: string): URL {
  return stripShellMarkers(new URL(url, window.location.origin));
}

export function isFragmentReadyPath(url: string): boolean {
  return FRAGMENT_READY_PATHS.includes(pathOnly(url));
}

/** 위 메뉴에는 없지만 조각을 내주는 화면. */
export function isSubordinateShellFragmentPath(url: string): boolean {
  const path = pathOnly(url);
  return path === '/erp/shipment-settings' || /^\/erp\/drawing-workbench\/\d+$/.test(path);
}

/** 문서를 새로 열지 않고 본문만 갈아 끼울 수 있는 주소인지 본다. */
export function isShellFragmentSwapUrl(url: string): boolean {
  return isFragmentReadyPath(url) || isSubordinateShellFragmentPath(url);
}

/** 받아 두면 안 되는 화면은 지금 없다. 밖에서 부르는 이름이라 남겨 둔다. */
export function isFragmentCacheable(_url: string): boolean {
  return true;
}

/** 쿼리의 차례만 다른 주소는 열쇠가 같다. */
export function getCacheKey(url: string): string {
  const { pathname, searchParams } = new URL(url, window.location.origin);
  const names = Array.from(new Set(searchParams.keys())).sort();
  const parts = names.flatMap((name) =>
    searchParams.getAll(name).sort().map((value) => `${encodeURIComponent(name)}=${encodeURIComponent(value)}`));
  return pathname + (parts.length ? `?${parts.join('&')}` : '');
}

/** 서버가 마지막에 내준 주소. 다른 사이트이거나 조각을 내주지 않는 화면이면 null 이다. */
export function canonicalFromFetchResponse(responseUrl: string | null): URL | null {
  if (!responseUrl) return null;
  let url: URL;
  try {
    url = new URL(responseUrl, window.location.origin);
  } catch {
    return null; // 주소로 읽을 수 없으면 믿고 옮겨 갈 수 없다.
  }
  if (url.origin !== window.location.origin) return null;
  stripShellMarkers(url);
  return isShellFragmentSwapUrl(url.href) ? url : null;
}
