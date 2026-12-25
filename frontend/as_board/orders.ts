/**
 * 주문 하나가 PC 표와 휴대폰 카드에 함께 그려지므로, 두 곳에서 그 주문의 자리를 찾는다.
 * 주문 번호(data-order-id)는 표의 줄과 카드에만 적혀 있다. 그 안의 단추와 칸은 위로 올라가 찾는다.
 */

function getOrderScopes(orderId: string): HTMLElement[] {
  if (!orderId) return [];
  return Array.from(document.querySelectorAll<HTMLElement>(`[data-order-id="${orderId}"]`));
}

/** 그 주문이 그려진 모든 자리에서 찾는다. 저장한 값을 두 곳에 함께 맞출 때 쓴다. */
export function findInOrderScopes<Found extends HTMLElement = HTMLElement>(orderId: string, selector: string): Found[] {
  const found = new Set<Found>();
  getOrderScopes(orderId).forEach((scope) => {
    if (scope.matches(selector)) found.add(scope as Found);
    scope.querySelectorAll<Found>(selector).forEach((element) => found.add(element));
  });
  return Array.from(found);
}

export function findOneInOrderScopes<Found extends HTMLElement = HTMLElement>(orderId: string, selector: string): Found | null {
  return findInOrderScopes<Found>(orderId, selector)[0] ?? null;
}

/** 이 요소가 든 주문의 번호. 스스로 번호를 들고 있으면 그것을 쓴다. */
export function orderIdOf(element: HTMLElement | null): string {
  if (!element) return '';
  if (element.dataset.orderId) return element.dataset.orderId;
  return element.closest<HTMLElement>('[data-order-id]')?.dataset.orderId || '';
}

export function getDateInputsForOrder(orderId: string, field: string): HTMLInputElement[] {
  if (!orderId || !field) return [];
  return findInOrderScopes<HTMLInputElement>(orderId, `.editable-date-as[data-field="${field}"]`);
}

export function getTableRowForOrder(orderId: string): HTMLTableRowElement | null {
  return orderId ? document.querySelector<HTMLTableRowElement>(`tr[data-order-id="${orderId}"]`) : null;
}

export function getCardForOrder(orderId: string): HTMLElement | null {
  return orderId ? document.querySelector<HTMLElement>(`.erp-pro-order-card[data-order-id="${orderId}"]`) : null;
}
