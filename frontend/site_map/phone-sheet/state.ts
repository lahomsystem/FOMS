/** 휴대폰 아래 창이 함께 쓰는 값. */

export type Snap = 'peek' | 'half' | 'full';

// 휴대폰으로 보는 조건. foms-shell.css · map-mobile.css 와 글자까지 같아야 한다.
const GATE = '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';
export const SNAP_KEY = 'fomsMapSheetSnap';
/** 창이 멈추는 세 높이. 낮은 것부터 적는다. */
export const SNAPS: readonly Snap[] = ['peek', 'half', 'full'];
// map-mobile.css 의 --fmm-peek · --fmm-half 와 같아야 한다. 다르면 창이 엉뚱한 자리에 멈춘다.
export const PEEK_PX = 64;
export const HALF_RATIO = 0.52;
/** 1밀리초에 이만큼(px)보다 빠르게 튕기면 다음 높이로 넘긴다. */
export const FLICK_VELOCITY = 0.5;
/** 목록을 넘기는지 창을 끄는지 가르는 거리(px). */
export const DRAG_THRESHOLD = 8;
/** 지도를 누른 것으로 치는 거리(px)와 시간(밀리초). 넘으면 지도를 민 것이다. */
export const TAP_SLOP = 10;
export const TAP_MS = 400;

// 아래 다섯은 findParts 가 채운다.
export let panel: HTMLElement;
export let header: HTMLElement;
export let listContent: HTMLElement;
export let detailPanel: HTMLElement;
export let mapLeft: HTMLElement | null = null;

export const mq = window.matchMedia(GATE);
export let mobileOn = false;

/** 화면에서 창의 조각을 찾아 둔다. 하나라도 없으면 false 이고 아래 창을 쓰지 않는다. */
export function findParts(): boolean {
  const detail = document.getElementById('order-detail-panel');
  if (!detail) return false;
  detailPanel = detail;
  const sheet = document.querySelector<HTMLElement>('.map-right-panel');
  const top = sheet?.querySelector<HTMLElement>('.order-list-header');
  const list = document.getElementById('order-list-content');
  if (!sheet || !top || !list) return false;
  panel = sheet;
  header = top;
  listContent = list;
  mapLeft = document.querySelector<HTMLElement>('.map-left');
  return true;
}

export function setMobileOn(on: boolean): void {
  mobileOn = on;
}

export function isSnap(name: string | null | undefined): name is Snap {
  return SNAPS.some((snap) => snap === name);
}
