/** 화면 틀의 바뀜을 지켜본다. */

/** 다른 화면으로 옮겨 이 화면이 사라지면 알리는 신호. */
const SWAP_EVENTS = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'];

/** 지켜보기를 그만두는 함수. */
export type Stop = () => void;

export function watchAttribute(node: Element, attribute: string, onWrite: () => void): Stop {
  const observer = new MutationObserver(onWrite);
  observer.observe(node, { attributes: true, attributeFilter: [attribute] });
  return () => observer.disconnect();
}

/** 화면이 다른 화면으로 바뀌어 `root` 가 떨어져 나가면 지켜보던 것과 기다리던 것을 모두 그만둔다. */
export function stopWhenRemoved(root: HTMLElement, stops: readonly Stop[]): void {
  const swapped = (): void => {
    if (root.isConnected) return;
    for (const stop of stops) stop();
    for (const name of SWAP_EVENTS) document.removeEventListener(name, swapped);
  };
  for (const name of SWAP_EVENTS) document.addEventListener(name, swapped);
}
