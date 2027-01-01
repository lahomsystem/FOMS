/**
 * 표시를 받는 동안 내가 저장한 주문을 적어 둔다.
 * 그때 온 답은 저장하기 앞의 것일 수 있어, 그 주문은 그리지 않고 다음에 다시 받는다.
 */

import type { Synced } from './sync-request';

interface Row { order_id?: number | string | null }
interface WrittenData extends Row { mark?: Row | null; applied?: Row[]; skipped?: Row[] }
type Written = Row & { data?: WrittenData | null };

const orders = new Set<string>();
/** 어느 주문인지 적히지 않은 저장이 있었다. 제작 완료가 그렇다. */
let unknown = false;

export function forgetWrites(): void {
  orders.clear();
  unknown = false;
}

export function noteWrite(event: Event): void {
  const detail = (event as CustomEvent<Written | null>).detail ?? {};
  const data = detail.data ?? {};
  const ids = [detail, data, data.mark, ...data.applied ?? [], ...data.skipped ?? []].flatMap((row) => row?.order_id || []);
  for (const id of ids) orders.add(String(id));
  if (!ids.length) unknown = true;
}

export const hasWrites = (): boolean => unknown || orders.size > 0;

const isWritten = (id: unknown): boolean => unknown || orders.has(String(id));
const others = <T>(byOrder: Record<string, T>): Record<string, T> => Object.fromEntries(Object.entries(byOrder).filter(([id]) => !isWritten(id)));

/** 내가 저장한 주문을 뺀 답. `force` 면 막힌 것은 빼지 않는다. 저장을 거절당하자마자 그 까닭을 그릴 때다. */
export const withoutWritten = (synced: Synced, force: boolean): Synced => ({
  ...synced,
  marks: synced.marks.filter((mark) => !isWritten(mark.order_id)),
  blocks: force ? synced.blocks : others(synced.blocks),
  finish: others(synced.finish),
});
