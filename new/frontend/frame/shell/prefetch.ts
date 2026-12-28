/** 직원이 곧 열 화면을 미리 받는다. 받아만 두고 본문은 바꾸지 않는다. */
import { PRIMARY_NAV_PATHS, getCacheKey, isShellFragmentSwapUrl, pathOnly, shellUrl } from './addresses';
import { cacheGet } from './cache';
import { fetchFragment, inflightFetch } from './fetch';
import { afterNextPaint, saveDataRequested, whenIdle } from './idle';
import { loadSeedIndex } from './seeds';
import { backgroundWaitMs, traffic } from './traffic';
import { PREFETCH_ALLOW_PATHS } from './who';

/** 처음 연 뒤 메뉴 차례대로 미리 받을 화면 수. */
const IDLE_PREFETCH_MAX = 3;
/** 폰 아래 탭에서 미리 받을 화면 수. */
const NAV_PREWARM_MAX = 5;
const PREWARM_STEP_MS = 400;
/** 폰 메뉴 서랍을 열 때 미리 받을 화면 수. */
const DRAWER_PREWARM_MAX = 4;
/** 직원이 화면을 옮겨 끊긴 것을 다시 받는 횟수. 넘으면 다음 화면으로 넘어간다. */
const PREWARM_MAX_RETRIES = 3;

export interface PrefetchOptions {
  /** 받아 둔 것이 있어도 다시 받는다. */
  force?: boolean;
  /** 직원이 화면을 옮기면 끊는다. `force` 도 똑같이 끊는다. */
  background?: boolean;
}

/** 받았으면 true, 못 받았으면 false, 직원이 화면을 옮겨 끊겼으면 'aborted'. */
export type PrefetchResult = boolean | 'aborted';

interface ShellLink {
  key: string;
  path: string;
}

function settlePrefetch(fragment: Promise<unknown>): Promise<PrefetchResult> {
  return fragment.then(
    () => true,
    (error: { name?: string } | null) => (error?.name === 'AbortError' ? 'aborted' : false),
  );
}

/** 받을 것이 없으면 null 을 돌려준다. 이미 받는 중이면 그것을 함께 기다린다. */
export function prefetchShellFragment(url: string, { force = false, background = false }: PrefetchOptions = {}): Promise<PrefetchResult> | null {
  const canonical = shellUrl(url);
  if (!isShellFragmentSwapUrl(canonical.href)) return null;
  if (PREFETCH_ALLOW_PATHS && !PREFETCH_ALLOW_PATHS.includes(canonical.pathname)) return null;
  const key = getCacheKey(canonical.href);
  if (!force && cacheGet(key)) return null;
  return settlePrefetch(inflightFetch(key) ?? fetchFragment(canonical, { background: background || force }));
}

function readShellLink(link: HTMLAnchorElement): ShellLink | null {
  if (link.hasAttribute('data-foms-erp-no-shell')) return null;
  let url: URL;
  try {
    url = shellUrl(link.href);
  } catch {
    return null; // 주소로 읽을 수 없는 링크는 미리 받을 것이 없다.
  }
  if (url.origin !== window.location.origin || !isShellFragmentSwapUrl(url.href)) return null;
  return { key: getCacheKey(url.href), path: url.pathname + url.search };
}

/** 그 안의 링크가 여는 화면. 지금 보고 있는 화면은 뺀다. */
function shellLinksIn(box: Element): ShellLink[] {
  const here = getCacheKey(window.location.href);
  return Array.from(box.querySelectorAll<HTMLAnchorElement>('a[href]'), readShellLink)
    .filter((link): link is ShellLink => link !== null && link.key !== here);
}

/** 폰 아래 탭이 여는 화면. 태블릿이나 PC 라 아래 탭이 보이지 않으면 null 이다. */
function visibleBottomNavTargets(): string[] | null {
  const nav = document.querySelector('.erp-mobile-bottom-nav');
  if (!nav || !nav.getClientRects().length) return null;
  return Array.from(new Set(shellLinksIn(nav).map((link) => link.path))).slice(0, NAV_PREWARM_MAX);
}

/** 메뉴 서랍이 여는 화면 가운데 아직 받아 두지 않은 것. */
function drawerShellTargets(drawer: Element): string[] {
  return shellLinksIn(drawer)
    .filter(({ key }) => !inflightFetch(key) && !cacheGet(key))
    .slice(0, DRAWER_PREWARM_MAX)
    .map((link) => link.path);
}

const prefetchInBackground = (path: string): Promise<PrefetchResult> | null =>
  prefetchShellFragment(window.location.origin + path, { background: true });

/** 메뉴 서랍이 열리면 그 안의 화면을 미리 받는다. 여는 움직임이 끊기지 않게 서랍을 그린 뒤에 시작한다. */
export function prewarmDrawerOnOpen(event: Event): void {
  const drawer = document.getElementById('erp-mobile-menu-drawer');
  if (!drawer || event.target !== drawer) return;
  const navAtOpen = traffic.lastUserNavTs;
  afterNextPaint(() => {
    if (traffic.lastUserNavTs !== navAtOpen || saveDataRequested() || !visibleBottomNavTargets()) return;
    drawerShellTargets(drawer).forEach(prefetchInBackground);
  });
}

/** 한 번에 하나씩, 브라우저가 한가하고 직원이 화면을 옮기지 않을 때 받는다. */
function warmInTurn(paths: string[]): void {
  let at = 0;
  let retries = 0;
  const advance = (result: PrefetchResult | null): void => {
    const again = result === 'aborted' && retries < PREWARM_MAX_RETRIES;
    retries = again ? retries + 1 : 0;
    if (!again) at += 1;
    whenIdle(next, PREWARM_STEP_MS);
  };
  const next = (): void => {
    const path = paths[at];
    if (path === undefined) return;
    const wait = backgroundWaitMs();
    if (wait > 0) {
      whenIdle(next, wait);
      return;
    }
    const running = prefetchInBackground(path);
    if (running) running.then(advance);
    else advance(null);
  };
  next();
}

/** 문서를 처음 연 뒤 한가할 때, 아래 탭의 화면과 메뉴 앞쪽 화면을 미리 받는다. */
export function scheduleIdlePrimaryPrefetch(): void {
  // 다른 직원이 이 탭에 남긴 조각을 지울 때이기도 하다.
  loadSeedIndex();
  const here = pathOnly(window.location.href);
  const menu = PRIMARY_NAV_PATHS.filter((path) => path !== here).slice(0, IDLE_PREFETCH_MAX);
  const byKey = new Map<string, string>();
  for (const path of [...(visibleBottomNavTargets() ?? []), ...menu]) {
    const key = getCacheKey(window.location.origin + path);
    if (!byKey.has(key)) byKey.set(key, path);
  }
  warmInTurn(Array.from(byKey.values()));
}
