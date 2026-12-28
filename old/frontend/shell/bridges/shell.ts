/** 화면 조각을 갈아 끼우는 셸(erp-shell.js). */

interface NavigateOptions {
  fromPopState?: boolean;
  /** 받아 둔 화면을 쓰지 않고 새로 받는다. */
  bypassCache?: boolean;
  /** 방문 기록을 늘리지 않고 지금 것을 바꾼다. */
  replaceHistory?: boolean;
}

interface PrefetchOptions {
  force?: boolean;
  background?: boolean;
}

export interface ErpShell {
  PRIMARY_NAV_PATHS: string[];
  FRAGMENT_READY_PATHS: string[];
  isShellFragmentSwapUrl(url: string): boolean;
  isFragmentCacheable(url: string): boolean;
  /** 받을 수 없는 주소면 null. */
  prefetchShellFragment(url: string, options?: PrefetchOptions): Promise<boolean | 'aborted'> | null;
  getCacheKey(url: string): string;
  syncRenderedUrl(): void;
  navigateByShell(url: string, options?: NavigateOptions): Promise<unknown>;
  beginShellNavigationPending(): void;
  /** 그 주소의 받아 둔 화면을 버린다. 주소 없이 부르거나 true 를 주면 모두 버린다. */
  invalidateFragmentCache(urlOrAll?: string | boolean): void;
  invalidatePrimaryNavFragmentCache(): void;
  invalidateFreshTtlSurfaces(): void;
  refreshFreshTtlSurfaces(): void;
}

/** 셸이 없는 화면이면 null. 다른 스크립트가 셸의 함수를 나중에 바꾸기도 하므로 받은 것을 담아 두지 말고 쓸 때마다 부른다. */
export function shell(): ErpShell | null {
  return (window as Window & { FOMS_ERP_SHELL?: ErpShell }).FOMS_ERP_SHELL ?? null;
}
