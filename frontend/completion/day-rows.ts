/** 시공을 끝낸 뒤 AS 가 걸린 집을 본 시공일에도 보여 주는 줄. 끝난 집 숫자에는 세지 않는다. */
import { numberedRow } from './cards';
import { NOTHING, type Html } from './lib/html';
import { isAsOpen, itemsText } from './lib/orders';
import { AS_OPEN_CHIP, photoCountChip } from './lib/parts';
import type { Order } from './lib/types';

/** 사진 장수와, AS 가 접수된 집이면 'AS 접수' 배지. */
export function buildChips(order: Order): Html[] {
  return [photoCountChip(order.photo_count), asOpenBadge(order)];
}

export function asOpenBadge(order: Order): Html {
  return isAsOpen(order) ? AS_OPEN_CHIP : NOTHING;
}

export function buildDayRow(order: Order): Html {
  return numberedRow(order, itemsText(order), buildChips(order));
}
