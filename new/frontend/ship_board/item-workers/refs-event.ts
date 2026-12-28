/** 저장하면서 품목 참조가 바뀌면 시공자 칸과 상차 단추가 서로 알린다. */

/** 옛 참조에서 새 참조로. */
export type MovedRefs = Record<string, string>;

const CHANGED = 'foms:ship-refs-changed';

declare global {
  interface DocumentEventMap {
    [CHANGED]: CustomEvent<{ orderId: string; refs: MovedRefs }>;
  }
}

/** 바뀐 것이 있을 때만 알린다. */
export function announceMovedRefs(orderId: string, refs: MovedRefs): void {
  if (Object.keys(refs).length) document.dispatchEvent(new CustomEvent(CHANGED, { detail: { orderId, refs } }));
}
