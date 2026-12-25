/** 문서 전체에서 누름과 끌기를 듣는다. 창과 줄이 나중에 그려져도 듣게 하려고 문서에 건다. */
import type { Stop } from '../../shell/screen';
import { stopWhenRemoved } from '../../shell/screen';

type Listeners = { [Name in keyof DocumentEventMap]?: (event: DocumentEventMap[Name]) => void };

/** 이 화면이 보이는 동안만 듣는다. 화면을 떠나면 `stops` 도 함께 부른다. */
export function listenOnDocument(root: HTMLElement, listeners: Listeners, stops: readonly Stop[] = []): void {
  const heard = Object.entries(listeners) as [string, EventListener][];
  for (const [name, listener] of heard) document.addEventListener(name, listener);
  stopWhenRemoved(root, [
    () => heard.forEach(([name, listener]) => document.removeEventListener(name, listener)),
    ...stops,
  ]);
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
