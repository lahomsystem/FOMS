/** 자수를 읽지 못해 시공비 줄이 생기지 않은 품목을 내역 표에 보인다. 합계에는 들지 않는다. */

import { add, make } from '../dom';
import type { DetailRow, PendingLine } from '../line-types';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Day } from '../types';
import { textButton } from './small-table';

/** 같은 주문의 마지막 줄 바로 뒤에 끼운다. 같은 주문이 없으면 맨 끝이다. */
export function withPending({ pending = [] }: Day, rows: readonly DetailRow[]): DetailRow[] {
  const placed = [...rows];
  for (const line of pending) {
    const last = placed.map((row) => row.line.order_id).lastIndexOf(line.order_id);
    placed.splice(last < 0 ? placed.length : last + 1, 0, { kind: 'pending', line });
  }
  return placed;
}

export function pendingProductCell(line: PendingLine): HTMLTableCellElement {
  return add(make('td'), make('div', '', line.item_name || '(이름 없음)'));
}

/** 자수 칸. 마감 전이면 확인 필요에서 그 품목 카드를 여는 단추를 둔다. */
export function pendingUnitsCell(tab: Tab, day: string, { order_id: orderId, item_ref: itemRef }: PendingLine): HTMLTableCellElement {
  return add(make('td', 's-ipp-num'),
    make('span', 's-ipp-pend-units', '자수를 못 읽음'),
    make('span', 's-ipp-pend-note', '가로에 숫자가 없습니다 · 확인 필요에서 자수를 넣어 주세요'),
    canWrite(tab, day) && textButton('s-ipp-addbtn s-ipp-pend-go', '자수 넣기', () => {
      tab.parts.detail.close();
      tab.parts.issues.show({ orderId, itemRef });
    }));
}
