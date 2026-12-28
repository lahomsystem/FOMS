/** 이 직원에게 어떤 화면을 미리 받아 줄지 가린다. */
import { FRESH_TTL_PATHS, PRODUCTION_HOME_PATH, pathOnly, shellUrl } from './addresses';

/** 서버가 셸을 싣는 script 태그에 적어 둔 값. 태그가 없으면 null 이다. */
const readScriptTag = (name: string): string | null =>
  document.querySelector(`script[${name}]`)?.getAttribute(name) ?? null;

/**
 * 미리 받아도 되는 경로. 볼 수 있는 화면이 정해진 직원에게만 서버가 적어 준다.
 * 못 여는 화면을 미리 받으면 서버가 홈으로 돌려보내 헛걸음이 된다. null 이면 모두 받는다.
 */
export const PREFETCH_ALLOW_PATHS: string[] | null =
  readScriptTag('data-foms-prefetch-allow')?.split(/\s+/).filter(Boolean) ?? null;

/** 생산 화면에서 일하는 직원(관리자 · 생산팀)인지. */
const PRODUCTION_WORK_USER = readScriptTag('data-foms-production-work') === '1';

/** 생산팀이거나, 공장 태블릿처럼 옆 메뉴가 보이는 기기면 생산 첫 화면을 늘 새것으로 둔다. */
export function productionIsWorkScreen(): boolean {
  if (PRODUCTION_WORK_USER) return true;
  const rail = document.querySelector('.foms-tablet-rail');
  return !!rail && rail.getClientRects().length > 0;
}

/**
 * 생산 첫 화면을 보고 있으면 때맞춰 받기(`heartbeat`)에서는 뺀다. 받아도 보이는 화면은 그대로라 헛일이다.
 * 다른 창에 갔다가 돌아왔을 때는 보고 있던 주소 그대로 묻는다.
 */
function productionPath(heartbeat: boolean): string | null {
  if (pathOnly(window.location.href) !== PRODUCTION_HOME_PATH) {
    return productionIsWorkScreen() ? PRODUCTION_HOME_PATH : null;
  }
  if (heartbeat) return null;
  const { pathname, search } = shellUrl(window.location.href);
  return pathname + search;
}

/** 때맞춰, 또는 직원이 돌아왔을 때 새로 받을 화면. */
export function freshRefreshPaths(heartbeat: boolean): string[] {
  return FRESH_TTL_PATHS
    .map((path) => (path === PRODUCTION_HOME_PATH ? productionPath(heartbeat) : path))
    .filter((path): path is string => path !== null);
}
