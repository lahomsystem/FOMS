/** 누른 알림이나 재시공 단추에 맞는 줄로 가서 잠깐 눈에 띄게 한다. */
import { listenOnDocument } from '../lib/listen';

const MARK_CLASS = 'erp-ship-focus-mark';
const ROW_SELECTOR = 'tr[data-order-id], [data-ship-ph-row], article.queue-card, [data-rmk-row]';

function clearMark(): void {
  for (const marked of document.querySelectorAll(`.${MARK_CLASS}`)) marked.classList.remove(MARK_CLASS);
}

/** 줄에 옅은 테두리를 두른다. 다른 줄을 누를 때까지 남는다. */
export function markRow(row: Element): void {
  clearMark();
  row.classList.add(MARK_CLASS);
}

/** 맨 위 재시공 묶음에서 그 주문을 짚는다. 묶음에 없으면(재시공이 끝남) 거짓을 돌려준다. */
export function focusRemake(orderId: string): boolean {
  const row = document.querySelector(`[data-ship-rmk] [data-rmk-row][data-order="${orderId}"]`);
  if (!row) return false;
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  row.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'center' });
  markRow(row);
  return true;
}

/** 다른 출고 줄을 누르면 테두리를 지운다. 빈 자리를 누른 것은 그대로 둔다. */
function onClick({ target }: Event): void {
  const marked = document.querySelector(`.${MARK_CLASS}`);
  if (!marked || !(target instanceof Element)) return;
  const row = target.closest(ROW_SELECTOR);
  if (row && row !== marked) clearMark();
}

export function startFocusMark(root: HTMLElement): void {
  listenOnDocument(root, { click: onClick });
}
