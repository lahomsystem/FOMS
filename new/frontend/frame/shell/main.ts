/** 셸을 켠다. 같은 이벤트를 듣는 것끼리 차례가 있으므로 줄을 바꿔 놓지 않는다. */
import { shell, type ErpShell } from '../../shell/bridges/shell';
import { offer } from '../../shell/hub';
import { FRAGMENT_READY_PATHS, PRIMARY_NAV_PATHS, getCacheKey, isFragmentCacheable, isShellFragmentSwapUrl } from './addresses';
import { bindAnchors } from './anchors';
import { invalidateFragmentCache, invalidateFreshTtlSurfaces, invalidatePrimaryNavFragmentCache } from './cache';
import { bindHeartbeat, refreshFreshTtlSurfaces } from './heartbeat';
import { beginShellNavigationPending } from './loading';
import { navigateByShell } from './navigate';
import { bindOmittedSurface } from './omitted-surface';
import { prefetchShellFragment } from './prefetch';
import { syncRenderedUrl } from './swap';

const api: ErpShell = {
  PRIMARY_NAV_PATHS,
  FRAGMENT_READY_PATHS,
  isShellFragmentSwapUrl,
  isFragmentCacheable,
  prefetchShellFragment,
  getCacheKey,
  syncRenderedUrl,
  navigateByShell,
  beginShellNavigationPending,
  invalidateFragmentCache,
  invalidatePrimaryNavFragmentCache,
  invalidateFreshTtlSurfaces,
  refreshFreshTtlSurfaces,
};

bindAnchors();
bindHeartbeat();
bindOmittedSurface();
offer('FOMS_ERP_SHELL', Object.assign(shell() ?? {}, api), { forOldScripts: true });
