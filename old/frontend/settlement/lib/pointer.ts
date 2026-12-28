/** 마우스와 키보드로 차트를 짚는 일과, 짚은 자리 옆에 말풍선을 놓는 일. */

import { uiZoom } from './dom';

/** 말풍선과 창 끝 사이에 남기는 틈. */
const EDGE = 8;

/** `area` 에 마우스를 올리거나 Tab 키로 옮겨 가면 `show` 를, 벗어나면 `hide` 를 부른다. */
export function onPoint(area: SVGElement, show: (x: number, y: number) => void, hide: () => void): void {
  area.addEventListener('pointermove', (event) => show(event.clientX, event.clientY));
  area.addEventListener('pointerleave', hide);
  area.addEventListener('focus', () => {
    const { left, top, width } = area.getBoundingClientRect();
    show(left + width / 2, top + 30);
  });
  area.addEventListener('blur', hide);
}

/** 말풍선을 놓을 자리. 짚은 자리 옆에 두고, 창 밖으로 나가면 반대쪽으로 넘긴다. */
export function besidePointer(box: HTMLElement, x: number, y: number): { left: string; top: string } {
  const { width, height } = box.getBoundingClientRect();
  const left = x + 14 + width > window.innerWidth - EDGE ? x - width - 12 : x + 14;
  const top = y + 16 + height > window.innerHeight - EDGE ? y - height - 12 : y + 16;
  return { left: `${Math.max(4, left) / uiZoom()}px`, top: `${Math.max(4, top) / uiZoom()}px` };
}
