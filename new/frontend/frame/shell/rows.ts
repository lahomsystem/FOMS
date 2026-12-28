/** 받아 둔 화면 조각과 넣은 차례. */

const CACHE_MAX_ENTRIES = 28;

export interface CacheRow {
  html: string;
  /** 받거나 서버가 그대로라고 알려 준 때. */
  ts: number;
  etag: string | null;
  /** 이 조각을 그린 버전과 구역 스위치. 서버가 알려 주지 않았으면 비어 있다. */
  release: string;
}

const rows = new Map<string, CacheRow>();
/** 넣은 차례. `dropCacheRow` 로 버린 열쇠는 여기 남아 있어 개수에 든다. */
const order: string[] = [];

function leaveOrder(key: string): void {
  const at = order.indexOf(key);
  if (at >= 0) order.splice(at, 1);
}

/** 오래된 줄도 돌려준다. 그 줄의 ETag 로 서버에 바뀌었는지만 물을 수 있다. */
export function cacheRow(key: string): CacheRow | undefined {
  return rows.get(key);
}

export function putRow(key: string, row: CacheRow): void {
  if (rows.has(key)) leaveOrder(key);
  rows.set(key, row);
  order.push(key);
  while (order.length > CACHE_MAX_ENTRIES) rows.delete(order.shift()!);
}

/** 서버가 다른 주소로 돌려보낸 열쇠의 조각만 버린다. 차례는 건드리지 않는다. */
export function dropCacheRow(key: string): void {
  rows.delete(key);
}

export function removeRow(key: string): void {
  rows.delete(key);
  leaveOrder(key);
}

export function clearRows(): void {
  rows.clear();
  order.length = 0;
}

/** 나중에 넣은 것부터. */
export function newestRows(): [string, CacheRow][] {
  return order.slice().reverse().flatMap((key): [string, CacheRow][] => {
    const row = rows.get(key);
    return row ? [[key, row]] : [];
  });
}
