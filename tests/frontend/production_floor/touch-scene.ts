/** 펜과 손가락으로 누르는 장면. 시험 화면에는 칸 크기가 없으므로 `data-box="왼쪽,위,오른쪽,아래"` 로 정한다. */
import { vi } from 'vitest';
import type { Log } from './browser';

const boxOf = (node: Element): number[] => (node.getAttribute('data-box') ?? '0,0,0,0').split(',').map(Number);

/** 칸 크기 · 짚은 자리의 요소 · 시계를 흉내 낸다. */
export function layOut(visit = 'navigate'): void {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function box(this: Element) {
    const [left = 0, top = 0, right = 0, bottom = 0] = boxOf(this);
    return { left, top, right, bottom, width: right - left, height: bottom - top } as DOMRect;
  });
  vi.spyOn(document, 'elementFromPoint').mockImplementation((x, y) => {
    const hit = Array.from(document.querySelectorAll('[data-box]')).filter((node) => {
      const [left = 0, top = 0, right = 0, bottom = 0] = boxOf(node);
      return x >= left && x < right && y >= top && y < bottom;
    });
    return hit[hit.length - 1] ?? document.body;
  });
  const opened = Date.now();
  vi.stubGlobal('performance', { timeOrigin: opened, now: () => Date.now() - opened, getEntriesByType: () => [{ type: visit }] });
}

/** 사건을 쏘고, 브라우저가 제 할 일을 하게 두었는지 적는다. */
export function send(target: EventTarget, type: string, values: object, log: Log): Event {
  const event = new Event(type, { bubbles: true, cancelable: true });
  for (const [name, value] of Object.entries(values)) Object.defineProperty(event, name, { value, configurable: true });
  target.dispatchEvent(event);
  log.push([type, event.defaultPrevented]);
  return event;
}
