/** 문서 전체에서 누름과 끌기를 듣는다. 창과 줄이 나중에 그려져도 듣게 하려고 문서에 건다. */
import type { Stop } from '../../shell/screen';

type Listeners = { [Name in keyof DocumentEventMap]?: (event: DocumentEventMap[Name]) => void };

/** 셸이 화면을 갈아 끼우면 알리는 신호. */
const SWAP_EVENTS = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'];

/** 듣기 시작하고, 그만 듣는 함수를 돌려준다. */
export function hear(listeners: Listeners): Stop {
  const heard = Object.entries(listeners) as [string, EventListener][];
  for (const [name, listener] of heard) document.addEventListener(name, listener);
  return () => heard.forEach(([name, listener]) => document.removeEventListener(name, listener));
}

/**
 * 다음 출고 화면이 들어오면 그만둔다. 다른 탭으로 갔을 때는 그만두지 않는다. 열어 둔 창이 화면 밖에 남아 있고, 그 창의 단추도 눌려야 한다.
 * 다음 화면은 제 듣기를 새로 단다. 스위치를 꺼서 옛 화면이 들어와도 두 번 저장되지 않는다.
 */
export function stopWhenReplaced(root: HTMLElement, stops: readonly Stop[]): void {
  const swapped = (): void => {
    if (root.isConnected || !document.querySelector('.erp-dashboard-shipment')) return;
    for (const stop of stops) stop();
    for (const name of SWAP_EVENTS) document.removeEventListener(name, swapped);
  };
  for (const name of SWAP_EVENTS) document.addEventListener(name, swapped);
}

/** 다음 출고 화면이 들어올 때까지 듣는다. 그때 `stops` 도 함께 부른다. */
export function listenOnDocument(root: HTMLElement, listeners: Listeners, stops: readonly Stop[] = []): void {
  stopWhenReplaced(root, [hear(listeners), ...stops]);
}

/** 선택자마다 눌렀을 때 할 일. 앞에 적은 것부터 본다. */
export type Presses = Record<string, (element: HTMLButtonElement) => void>;

/** 누른 자리에 맞는 일을 하나 한다. 맞는 것이 없으면 거짓이다. */
export function pressFirst(target: Element, presses: Presses): boolean {
  for (const [selector, press] of Object.entries(presses)) {
    const pressed = target.closest<HTMLButtonElement>(selector);
    if (!pressed) continue;
    press(pressed);
    return true;
  }
  return false;
}
