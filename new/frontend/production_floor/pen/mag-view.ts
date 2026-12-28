/** 돋보기 칸에 도면의 어느 자리를 얼마나 크게 보일지 정하고 그린다. */
import { svgNode } from './ink-draw';
import type { Board, BoardInside, Ink, Point, Touching } from './types';

/** 도면 위에서 끄는 중인 틀. `dx` · `dy` 는 틀의 모서리에서 잡은 자리까지다. */
interface Drag {
  id: number;
  dx: number;
  dy: number;
}

/** 도면 위에 겹치는 층. 칸이 보고 있는 자리의 틀과, 쓰는 중인 선이 놓인다. */
interface Over {
  layer: SVGSVGElement;
  frame: SVGRectElement;
  wet: SVGPathElement;
}

/** 앱에 알려 줄 칸의 자리. */
export interface Seen {
  rect: { x: number; y: number; w: number; h: number };
  fx: number;
  fy: number;
  fw: number;
  fh: number;
  zoom: number;
}

/** 판 하나에 붙은 돋보기. */
export interface Magnifier {
  ink: Ink;
  inside: BoardInside;
  s: Board;
  img: HTMLImageElement;
  onChange?: () => void;
  viewer: HTMLElement;
  panel: HTMLElement;
  toggle: Element;
  /** 크게 쓰는 칸과 그 안의 그림. */
  box: HTMLElement;
  paper: SVGSVGElement;
  picture: SVGImageElement;
  copies: SVGGElement;
  wet: SVGPathElement;
  /** 긋는 중인 화살표나 화이트 네모. 처음 쓸 때 만든다. */
  wetShape: SVGGElement | null;
  /** 처음 켤 때 만든다. */
  over: Over | null;
  on: boolean;
  zoom: number;
  /** 칸이 보고 있는 도면의 자리(기록 좌표). */
  frame: { x: number; y: number; w: number; h: number };
  /** 줄을 바꿀 때 돌아갈 왼쪽 자리. */
  lineX: number;
  placed: boolean;
  drag: Drag | null;
  /** 틀을 손가락으로 끄는 동안에는 손 사건을 확대 쪽에 주지 않는다. */
  holdsFinger: boolean;
  /** 칸에서 받은 사건을 도면으로 넘기는 중이다. */
  forwarding: boolean;
  /** 도면으로 넘기고 있는 펜. */
  passing: number | null;
  /** 칸에서 바로 쓰고 있는 펜. */
  touching: Touching | null;
  tick: number;
  /** 마지막으로 잰 칸과 창의 크기. */
  sizes: string;
  locked: boolean | null;
  seen: Seen | null;
}

/** 저장 중이거나 버릴지 묻고 있으면 칸에서도 쓰지 못한다. */
export function isLocked({ s, viewer }: Magnifier): boolean {
  const question = viewer.querySelector<HTMLElement>('[data-pp-pask]');
  return !s.svg || !s.enabled || s.dead || (question !== null && !question.hidden);
}

export const boardRect = ({ s }: Magnifier): DOMRect => (s.svg as SVGSVGElement).getBoundingClientRect();

const within = (value: number, limit: number): number => Math.max(0, Math.min(limit, value));

/** 틀이 도면 밖으로 나가지 않게 옮긴다. */
export function moveFrame(mag: Magnifier, x: number, y: number): void {
  const { frame, s: { base } } = mag;
  frame.x = within(x, base.w - frame.w);
  frame.y = within(y, base.h - frame.h);
  drawFrame(mag);
}

function drawFrame({ frame, paper, over }: Magnifier): void {
  const [x, y, width, height] = [frame.x, frame.y, frame.w, frame.h].map((value) => Math.round(value * 100) / 100);
  paper.setAttribute('viewBox', `${x} ${y} ${width} ${height}`);
  if (over) for (const [name, value] of Object.entries({ x, y, width, height })) over.frame.setAttribute(name, String(value));
}

/** 돋보기를 껐을 때 도면이 화면에 뜨는 크기. 창에 맞추되 원래보다 키우지 않는다. */
function plainScale({ s, viewer }: Magnifier): number {
  const bar = viewer.querySelector<HTMLElement>('[data-pp-pbar]');
  const height = viewer.clientHeight - (bar?.offsetHeight ?? 0);
  const picture = { w: s.natural.w || s.base.w, h: s.natural.h || s.base.h };
  return Math.min(viewer.clientWidth, (height * picture.w) / (picture.h || 1), picture.w) / s.base.w;
}

/** 칸의 크기와 배율에 맞춰 틀의 크기를 다시 정한다. */
export function layout(mag: Magnifier): void {
  const { frame, paper, s: { base } } = mag;
  const scale = plainScale(mag) * mag.zoom;
  if (!(scale > 0)) return;
  frame.w = Math.min(base.w, paper.clientWidth / scale);
  frame.h = Math.min(base.h, paper.clientHeight / scale);
  moveFrame(mag, frame.x, frame.y);
}

/** 켜져 있는 동안 칸에 도면 그림과 지금까지의 기록을 옮겨 그린다. */
export function paintPad({ on, s, img, picture, copies }: Magnifier): void {
  if (!on || !s.svg) return;
  const source = img.currentSrc || img.src;
  if (picture.getAttribute('href') !== source) picture.setAttribute('href', source);
  picture.setAttribute('width', String(s.base.w));
  picture.setAttribute('height', String(s.base.h));
  copies.textContent = '';
  Array.from(s.svg.children).forEach((drawn) => copies.appendChild(drawn.cloneNode(true)));
}

/** 틀이 놓인 층을 쓰는 층과 같은 자리에 같은 확대로 둔다. */
export function follow({ s, over }: Magnifier): void {
  if (!s.svg || !over) return;
  for (const name of ['left', 'top', 'width', 'height', 'transform'] as const) {
    const value = s.svg.style[name];
    if (over.layer.style[name] !== value) over.layer.style[name] = value;
  }
}

export function makeOver({ s: { base } }: Magnifier): Over {
  const layer = svgNode('svg', {
    class: 'pp-ink pp-mag-over', viewBox: `0 0 ${base.w} ${base.h}`, preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false',
  });
  const frame = layer.appendChild(svgNode('rect', { class: 'pp-mag-frame', x: 0, y: 0, width: 0, height: 0 }));
  return { layer, frame, wet: layer.appendChild(svgNode('path', { class: 'pp-mag-wet', d: '' })) };
}

/** 처음 켤 때는 지금 화면에 보이는 도면의 왼쪽 위를 비춘다. */
export function placeFrame(mag: Magnifier): void {
  const { frame, inside: { stage }, s: { base } } = mag;
  const board = boardRect(mag);
  const shown = stage.getBoundingClientRect();
  let [x, y] = [frame.x, frame.y];
  if (board.width > 0 && board.height > 0) {
    x = ((Math.max(board.left, shown.left) - board.left) / board.width) * base.w;
    y = ((Math.max(board.top, shown.top) - board.top) / board.height) * base.h;
  }
  moveFrame(mag, x, y);
  mag.lineX = frame.x;
  mag.placed = true;
}

/** 도면에서 짚은 자리를 기록 좌표로 바꾼다. */
export function boardPoint(mag: Magnifier, { clientX, clientY }: PointerEvent): Point {
  const { left, top, width, height } = boardRect(mag);
  const { base } = mag.s;
  return [((clientX - left) / (width || 1)) * base.w, ((clientY - top) / (height || 1)) * base.h];
}
