/** 생산 첫 화면과 작업 시트가 함께 싣는 부품이 문서 · 창에 듣기를 달고, 그 화면이 사라지면 뗀다. */

import { type Stop, stopWhenRemoved } from '../../shell/screen';

const SCREEN = '[data-foms-prod-home], [data-foms-prod-sheet-page]';

/** 듣기를 달고, 떼는 함수를 돌려준다. */
export function listen<E extends Event>(target: EventTarget, type: string, hear: (event: E) => void, options: AddEventListenerOptions = {}): Stop {
  target.addEventListener(type, hear as EventListener, options);
  return () => target.removeEventListener(type, hear as EventListener, options);
}

export function whileShown(stops: readonly Stop[]): void {
  const screen = document.querySelector<HTMLElement>(SCREEN);
  if (screen) stopWhenRemoved(screen, stops);
}
