/**
 * 주문을 고치고 뒤로 가기로 목록에 돌아오면 브라우저가 고치기 전 화면을 보여 준다.
 * 저장한 화면이 돌아갈 목록 주소를 적어 두므로, 그 목록이면 새로 읽고 보던 자리로 내려간다.
 */

const reloadKey = 'foms:reload-order-list-after-erp-save';
const scrollKey = 'foms:restore-order-list-scroll';

function sameOrderListUrl(expectedUrl: string): boolean {
  if (!expectedUrl) return false;
  try {
    const expected = new URL(expectedUrl, window.location.origin);
    return expected.origin === window.location.origin
      && expected.pathname === window.location.pathname
      && expected.search === window.location.search;
  } catch {
    return false;
  }
}

/** 저장소를 막아 둔 브라우저에서는 적어 둔 것이 없는 것으로 본다. */
function isListToReload(): boolean {
  try {
    return sameOrderListUrl(sessionStorage.getItem(reloadKey) || '');
  } catch {
    return false;
  }
}

function cameBack(): boolean {
  const [entry] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[];
  return entry?.type === 'back_forward';
}

function takeScroll(): string {
  try {
    const saved = sessionStorage.getItem(scrollKey) || '';
    sessionStorage.removeItem(scrollKey);
    return saved;
  } catch {
    return '';
  }
}

window.addEventListener('pageshow', (event) => {
  if (!isListToReload() || !(event.persisted || cameBack())) return;
  try {
    sessionStorage.removeItem(reloadKey);
    sessionStorage.setItem(scrollKey, String(window.scrollY || document.documentElement.scrollTop || 0));
  } catch (error) {
    console.debug('보던 자리를 적어 두지 못했습니다.', error);
  }
  window.location.reload();
});

window.addEventListener('DOMContentLoaded', () => {
  // 뒤로 가기가 아니면 이미 새로 읽은 화면이다. 뒤로 가기면 pageshow 가 보고 지운다.
  if (isListToReload() && !cameBack()) sessionStorage.removeItem(reloadKey);
  const scrollY = parseInt(takeScroll(), 10);
  if (!(scrollY > 0)) return;
  requestAnimationFrame(() => { window.scrollTo(0, scrollY); });
});
