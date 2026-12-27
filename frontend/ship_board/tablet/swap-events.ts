/** 화면이나 그 안의 조각이 새로 들어왔다고 틀이 알리는 신호. */

/** `source` 는 조각을 넣은 곳이다. 화면을 통째로 바꿨을 때는 없다. */
export type PartSwapped = CustomEvent<{ source?: string } | null>;

declare global {
  interface DocumentEventMap {
    'foms:main-content-swapped': CustomEvent;
    'foms:erp-shell-fragment-swapped': PartSwapped;
  }
}
