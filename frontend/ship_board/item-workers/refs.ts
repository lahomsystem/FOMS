/** 저장한 뒤 같은 주문의 시공자 칸에 새 판 번호와 새 품목 참조를 적는다. */
import { parse } from './items';
import { renameOpened } from './panel';
import type { MovedRefs } from './refs-event';
import { announceMovedRefs } from './refs-event';

export function fixRefs(orderId: string, moved: MovedRefs): void {
  for (const cell of document.querySelectorAll(`[data-order-id="${orderId}"]`)) {
    const newRef = moved[cell.getAttribute('data-item-ref') ?? ''];
    if (newRef) cell.setAttribute('data-item-ref', newRef);
    if (!cell.hasAttribute('data-items')) continue;
    const items = parse(cell.getAttribute('data-items')).map(([ref, ...rest]) => [moved[ref] || ref, ...rest]);
    cell.setAttribute('data-items', JSON.stringify(items));
  }
  renameOpened(moved);
}

/** 판 번호를 맞춰 두지 않으면 다음 저장을 서버가 물리친다. */
export function synced(button: Element, { version, item_refs }: { version?: number | null; item_refs?: MovedRefs | null }): void {
  const moved = item_refs ?? {};
  const orderId = (button.closest('[data-order-id]') ?? button).getAttribute('data-order-id') ?? '';
  if (version != null) {
    for (const cell of document.querySelectorAll(`[data-order-id="${orderId}"][data-version]:not([data-names-old])`)) cell.setAttribute('data-version', String(version));
  }
  fixRefs(orderId, moved);
  announceMovedRefs(orderId, moved);
}
