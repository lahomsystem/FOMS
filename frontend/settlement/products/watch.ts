/** 화면의 바뀜을 지켜본다. 저마다 그만 보는 함수를 돌려준다. */

const RESIZE_WAIT_MS = 150;
const SWAP_EVENTS = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'] as const;

export type Stop = () => void;

export function watchAttribute(node: Element, attribute: string, onWrite: () => void): Stop {
  const observer = new MutationObserver(onWrite);
  observer.observe(node, { attributes: true, attributeFilter: [attribute] });
  return () => observer.disconnect();
}

/** 폭이 달라지면 잠깐 기다렸다가 한 번 알린다. 숨어서 폭이 0 일 때는 알리지 않는다. */
export function watchWidth(node: HTMLElement | null, onChange: () => void): Stop {
  if (!node || typeof ResizeObserver !== 'function') return () => undefined;
  let last = 0;
  let timer = 0;
  const observer = new ResizeObserver(() => {
    const width = node.clientWidth;
    if (!width || width === last) return;
    last = width;
    window.clearTimeout(timer);
    timer = window.setTimeout(onChange, RESIZE_WAIT_MS);
  });
  observer.observe(node);
  return () => {
    observer.disconnect();
    window.clearTimeout(timer);
  };
}

/** 화면이 다른 화면으로 바뀌어 `root` 가 떨어져 나가면 지켜보던 것을 모두 그만둔다. */
export function stopWhenRemoved(root: HTMLElement, stops: readonly Stop[]): void {
  const swapped = (): void => {
    if (root.isConnected) return;
    for (const stop of stops) stop();
    for (const name of SWAP_EVENTS) document.removeEventListener(name, swapped);
  };
  for (const name of SWAP_EVENTS) document.addEventListener(name, swapped);
}
