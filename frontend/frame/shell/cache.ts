/** 받아 둔 화면 조각을 넣고 꺼내고 버린다. */
import { FRESH_TTL_PATHS, PRIMARY_NAV_PATHS, getCacheKey } from './addresses';
import { cacheRow, clearRows, putRow, removeRow } from './rows';
import { scheduleSeedPersist } from './seeds';

export { cacheRow, dropCacheRow } from './rows';

const CACHE_TTL_MS = 5 * 60 * 1000;
/** 다른 직원이 자주 바꾸는 화면. 때맞춰 받기가 50초마다 돌아 이보다 먼저 새로 받는다. */
const FRESH_TTL_MS = 60 * 1000;

/** `etag` 는 다음에 받을 때 바뀌었는지만 물어보는 데, `release` 는 끼워도 되는지 보는 데 쓴다. */
export function cachePut(key: string, html: string, etag?: string | null, release = ''): void {
  putRow(key, { html, ts: Date.now(), etag: etag || null, release });
  if (etag) scheduleSeedPersist();
}

function cacheTtlForKey(key: string): number {
  const path = key.split('?', 1)[0]!;
  return FRESH_TTL_PATHS.includes(path) ? FRESH_TTL_MS : CACHE_TTL_MS;
}

/** 바로 써도 되는 조각만 돌려준다. 오래된 줄은 지우지 않는다. 그 ETag 로 서버에 물으면 다시 다 받지 않아도 된다. */
export function cacheGet(key: string): string | null {
  const row = cacheRow(key);
  return !row || Date.now() - row.ts > cacheTtlForKey(key) ? null : row.html;
}

/** 주문을 고친 뒤 받아 둔 조각을 버린다. 주소를 주면 그 화면만, 안 주거나 주소로 읽을 수 없으면 모두 버린다. */
export function invalidateFragmentCache(urlOrAll?: string | boolean): void {
  if (!urlOrAll || urlOrAll === true) {
    clearRows();
    return;
  }
  try {
    removeRow(getCacheKey(String(urlOrAll)));
  } catch {
    clearRows(); // 어느 화면인지 모르면 옛 조각이 남지 않게 모두 버린다.
  }
}

function invalidatePaths(paths: readonly string[]): void {
  paths.forEach((path) => invalidateFragmentCache(window.location.origin + path));
}

export function invalidatePrimaryNavFragmentCache(): void {
  invalidatePaths(PRIMARY_NAV_PATHS);
}

export function invalidateFreshTtlSurfaces(): void {
  invalidatePaths(FRESH_TTL_PATHS);
}
