/** 판 하나를 이루는 것과, 화면에 다시 그리는 일. */
import { drawObject } from './ink-draw';
import type { Live } from './live';
import type { Board, InkOptions, InkWatch } from './types';

export const MAX_OBJS = 20000;

export interface Desk {
  s: Board;
  opts: InkOptions;
  live: Live;
  watches: InkWatch[];
}

export function changed({ opts, watches }: Desk): void {
  opts.onChange?.();
  watches.forEach((watch) => watch.changed?.());
}

export function paint(desk: Desk): void {
  const { s, live } = desk;
  const { svg } = s;
  if (!svg) return;
  svg.textContent = '';
  s.lastG = null;
  s.objs.forEach((object, index) => { s.lastG = svg.appendChild(drawObject(object, index)); });
  live.place();
  changed(desk);
}

/** 더 쓸 수 없으면 알리고 true 를 준다. */
export function full({ s, opts }: Desk): boolean {
  if (s.objs.length < MAX_OBJS) return false;
  opts.onLimit?.();
  return true;
}

/** 쓰는 층을 그림과 같은 자리에 같은 크기와 확대로 맞춘다. */
export function fit({ s, opts: { img } }: Desk): void {
  if (!s.svg) return;
  Object.assign(s.svg.style, {
    left: `${img.offsetLeft}px`, top: `${img.offsetTop}px`, width: `${img.offsetWidth}px`, height: `${img.offsetHeight}px`, transform: img.style.transform,
  });
}
