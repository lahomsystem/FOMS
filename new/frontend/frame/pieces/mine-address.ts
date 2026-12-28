/** 내 것만 보기가 켜졌는지에 따라 ERP 주소의 `mine` · `tower_mine` 을 맞춘다. */

const ERP_PREFIX = '/erp/';
const ORDERS_DASHBOARD = '/erp/dashboard';

export function isErpPath(pathname: string): boolean {
  return (pathname || '').indexOf(ERP_PREFIX) === 0;
}

export function isOrdersDashboard(path: string): boolean {
  return path === ORDERS_DASHBOARD || path === `${ORDERS_DASHBOARD}/`;
}

/** 주문 현황에서 걸러 보거나 작업 목록을 연 주소. 이때는 주소에 `mine` 이 남아야 한다. */
export function ordersDashboardHasDrill(params: URLSearchParams): boolean {
  return !!(
    params.get('q') ||
    params.get('stage') ||
    params.get('urgent') === '1' ||
    params.get('has_alert') === '1' ||
    params.get('alert_type') ||
    params.get('team') ||
    params.get('mine') === '1' ||
    params.get('today') === '1' ||
    params.get('date') ||
    params.get('risk') ||
    params.get('view') === 'queue' ||
    params.get('focus_order')
  );
}

/** 걸러 보지 않은 주문 현황에는 `tower_mine`, 그 밖의 ERP 화면에는 `mine` 을 붙인다. */
function markMine(path: string, params: URLSearchParams): void {
  if (isOrdersDashboard(path) && !ordersDashboardHasDrill(params)) {
    params.delete('mine');
    params.set('tower_mine', '1');
    return;
  }
  params.set('mine', '1');
  // 걸러 보는 주문 현황으로 가는 주소는 적혀 있던 tower_mine 을 그대로 둔다.
  if (!isOrdersDashboard(path)) params.delete('tower_mine');
}

function unmarkMine(params: URLSearchParams): void {
  params.delete('mine');
  params.delete('tower_mine');
}

/** 주소에 '전체 보기'처럼 1 이 아닌 값이 적혀 있다. */
export function saysEveryone(params: URLSearchParams): boolean {
  return (params.has('mine') && params.get('mine') !== '1') ||
    (params.has('tower_mine') && params.get('tower_mine') !== '1');
}

/** 옮겨 갈 ERP 주소. 다른 곳으로 가는 주소와 '전체 보기'를 적은 주소는 그대로 둔다. */
export function decorateUrl(href: string, active: () => boolean): string {
  if (!href) return href;
  let url: URL;
  try {
    url = new URL(href, window.location.origin);
  } catch {
    return href;
  }
  if (url.origin !== window.location.origin || !isErpPath(url.pathname)) return href;
  if (saysEveryone(url.searchParams)) return href;
  if (active()) markMine(url.pathname, url.searchParams);
  else unmarkMine(url.searchParams);
  return url.pathname + url.search + url.hash;
}

/** 지금 화면의 주소를 켜짐(`on`)이나 꺼짐에 맞춘 것. */
export function currentUrlFor(on: boolean): string {
  const path = window.location.pathname || '';
  const params = new URLSearchParams(window.location.search);
  if (!on) {
    unmarkMine(params);
  } else if (isOrdersDashboard(path)) {
    // 지금 화면이 걸러 보는 주문 현황이면 tower_mine 을 지운다.
    if (ordersDashboardHasDrill(params)) params.delete('tower_mine');
    markMine(path, params);
  } else if (isErpPath(path)) {
    markMine(path, params);
  }
  const query = params.toString();
  return path + (query ? `?${query}` : '') + (window.location.hash || '');
}
