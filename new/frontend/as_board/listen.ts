/** 화면이 떠 있는 동안만 듣는 이벤트를 단다. 단 것은 main.ts 가 화면이 바뀔 때 한꺼번에 뗀다. */
import type { Stop } from '../shell/screen';

/** 화면을 떠날 때 부를 것들. 화면을 열 때마다 스크립트가 다시 돌아 빈 목록에서 시작한다. */
export const stops: Stop[] = [];

export function listen<Name extends keyof DocumentEventMap>(
  target: EventTarget | null,
  name: Name,
  handler: (event: DocumentEventMap[Name]) => unknown,
  capture = false,
): void {
  if (!target) return;
  const listener = handler as (event: Event) => unknown;
  target.addEventListener(name, listener, capture);
  stops.push(() => target.removeEventListener(name, listener, capture));
}

/** 눌린 자리에서 위로 올라가며 `selector` 에 맞는 것을 찾는다. 글자나 문서처럼 요소가 아닌 자리면 null 이다. */
export function closestOf<Found extends HTMLElement = HTMLElement>(event: Event, selector: string): Found | null {
  return event.target instanceof Element ? event.target.closest<Found>(selector) : null;
}
