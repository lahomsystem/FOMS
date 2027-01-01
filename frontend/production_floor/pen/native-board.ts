/** 앱이 펜을 받아 그릴 수 있게 쓰는 판의 자리 · 도구 · 잠김을 알린다. 바뀐 것만 보낸다. */
import { ask } from '../../shell/hub';
import { tenth } from './ink-draw';
import { type Place, post } from './native-app';
import type { BoardInside, Ink } from './types';

/**
 * 앱이 펜 힘으로 획을 가리는 문턱. `open` 과 함께 보내므로 앱을 다시 깔지 않고 바꿀 수 있다.
 * `revive_px` 안에서 힘이 빠졌다 돌아오면 한 획으로 잇는다. `stitch_…` 는 기기가 끊은 조각을 잇는 값인데, 빨리 쓴 글씨까지 붙어서 꺼 둔다.
 */
const GATE = { on: 0.09, off: 0.09, confirm: 0.2, revive_px: 10, stitch_ms: 0, stitch_px: 0 };

/** 돋보기 칸이 지금 보여 주는 곳. `f…` 는 도면에서 크게 보고 있는 틀이다. */
export interface MagnifierView {
  rect: Place;
  fx: number;
  fy: number;
  fw: number;
  fh: number;
}

/** 돋보기 가운데 앱 다리가 쓰는 것. 돋보기는 다른 묶음이라 `FomsPenMag` 으로 찾는다. */
export interface Magnifier {
  /** 꺼져 있으면 null 이다. */
  view: () => MagnifierView | null;
  /** 칸에서 쓸 때의 가는 굵기. */
  width: (width: number) => number;
  feed: (type: string, init: PointerEventInit) => void;
}

/** 앱에 이어 붙은 판 하나. `place` · `tool` · `magnified` 는 마지막으로 보낸 값이다. */
export interface Joined {
  ink: Ink;
  inside: BoardInside;
  open: boolean;
  locked: boolean;
  place: string;
  tool: string;
  magnified: string;
  /** 이미 넣은 획의 번호. */
  seen: number[];
}

export const link = {
  /** 앱이 답하기 전에는 인사말고는 아무것도 보내지 않는다. */
  ready: false,
  app: undefined as unknown,
  board: null as Joined | null,
  frame: 0,
};

export const magnifier = (): Magnifier | null => ask<Magnifier>('FomsPenMag');
export const magnified = (): MagnifierView | null => magnifier()?.view() ?? null;

/** 저장하는 중이거나 닫을지 묻는 줄이 떠 있으면 앱이 펜을 받지 않는다. */
export function isLocked({ inside: { s, stage } }: Joined): boolean {
  if (!s.enabled || s.dead) return true;
  const asking = stage.closest('[data-pp-viewer]')?.querySelector<HTMLElement>('[data-pp-pask]');
  return Boolean(asking && !asking.hidden);
}

/** 긴급 알림이나 이동할지 묻는 창이 도면을 덮고 있다. 앱이 펜을 놓아야 그 단추가 눌린다. 창이 뜰 때 쓰던 획은 그대로 받는다. */
const isCovered = (): boolean => document.querySelector('#foms-urgent-alert, .foms-floor-leave') !== null;

export function placeOf(node: Element): Place {
  const { left, top, width, height } = node.getBoundingClientRect();
  return { x: tenth(left), y: tenth(top), w: tenth(width), h: tenth(height) };
}

/** 그림을 키우면 쓰는 층이 위 메뉴까지 덮으므로, 그림 칸 안에서 보이는 자리도 함께 알린다. */
function visibleOf(svg: Element, stage: Element): Place {
  const layer = svg.getBoundingClientRect();
  const pane = stage.getBoundingClientRect();
  const x = Math.max(layer.left, pane.left);
  const y = Math.max(layer.top, pane.top);
  return {
    x: tenth(x), y: tenth(y),
    w: tenth(Math.max(0, Math.min(layer.right, pane.right) - x)), h: tenth(Math.max(0, Math.min(layer.bottom, pane.bottom) - y)),
  };
}

const placesOf = (svg: Element, stage: Element): { rect: Place; clip: Place } => ({ rect: placeOf(svg), clip: visibleOf(svg, stage) });

const screenScale = (): number => Number(window.devicePixelRatio) || 1;

/** 지금 도구로 쓴 선의 모양. 형광펜과 화이트는 판이 만드는 기록에서 읽는다. */
function lookOf({ s, startObj }: BoardInside): { tool: string; color: string; width: number; alpha: number } {
  const sample = s.tool === 'marker' || s.tool === 'white' ? startObj([0, 0]) : null;
  if (!sample) return { tool: s.tool === 'erase' ? 'eraser' : s.tool, color: s.color, width: s.width, alpha: 1 };
  // 앱은 화이트를 모른다. 붓은 흰 펜으로, 네모는 끌어서 그리는 화살표로 알린다.
  if (sample.type === 'rect') return { tool: 'arrow', color: sample.fill, width: s.width, alpha: 1 };
  return { tool: s.tool === 'white' ? 'pen' : s.tool, color: sample.stroke, width: sample.strokeWidth || s.width, alpha: sample.opacity || 1 };
}

function toolOf(inside: BoardInside): ReturnType<typeof lookOf> {
  const look = lookOf(inside);
  return magnified() ? { ...look, width: magnifier()?.width(look.width) ?? look.width } : look;
}

function tellOpen(board: Joined, svg: Element): void {
  const { s, stage } = board.inside;
  const tool = toolOf(board.inside);
  const view = magnified();
  const places = placesOf(svg, stage);
  Object.assign(board, {
    open: true, locked: false, place: JSON.stringify(places), tool: JSON.stringify(tool), magnified: view ? JSON.stringify(view) : '',
  });
  post({
    t: 'open', ...(view ? { rect: view.rect, clip: view.rect } : places), dpr: screenScale(),
    base_w: view ? view.fw : s.base.w, base_h: view ? view.fh : s.base.h, ...tool, gate: GATE,
  });
}

function tellPlace(board: Joined, svg: Element): void {
  const places = placesOf(svg, board.inside.stage);
  const place = JSON.stringify(places);
  if (place === board.place) return;
  board.place = place;
  post({ t: 'rect', ...places, dpr: screenScale() });
}

function tellTool(board: Joined): void {
  const look = toolOf(board.inside);
  const tool = JSON.stringify(look);
  if (tool === board.tool) return;
  board.tool = tool;
  post({ t: 'tool', ...look });
}

/** 판의 모습을 앱이 아는 것과 견줘 달라진 것만 알린다. */
export function tell(board: Joined): void {
  const { s } = board.inside;
  if (!link.ready || link.board !== board || s.dead || !s.svg) return;
  if (!board.open && !s.enabled) return;
  const view = magnified();
  // 돋보기를 켜거나 끄거나 틀을 옮기면 앱이 받는 자리가 통째로 바뀌므로 처음부터 다시 연다.
  if (!board.open || (view ? JSON.stringify(view) : '') !== board.magnified) tellOpen(board, s.svg);
  const locked = isLocked(board) || isCovered();
  if (locked !== board.locked) {
    board.locked = locked;
    post({ t: 'lock', on: locked });
  }
  if (!view) tellPlace(board, s.svg);
  tellTool(board);
}

function everyFrame(): void {
  link.frame = 0;
  if (!link.ready || !link.board) return;
  tell(link.board);
  link.frame = window.requestAnimationFrame(everyFrame);
}

/** 확대 · 이동 · 묻는 줄은 알려 주는 사건이 없으므로 프레임마다 본다. */
export function keepTelling(): void {
  if (!link.frame) everyFrame();
}
