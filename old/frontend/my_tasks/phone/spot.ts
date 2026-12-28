/** 단추를 둘 수 있는 자리와, 이 사람이 마지막에 놓은 자리. 자리는 모두 보이는 크기로 잰다. */
import { uiZoom } from './zoom';

export interface Point {
  x: number;
  y: number;
}

const GAP = 8;

/** 단추의 왼쪽 위가 놓일 수 있는 범위: 머리 줄과 아래 메뉴 사이. */
function range(button: HTMLElement): { from: Point; to: Point } {
  const zoom = uiZoom();
  const headerEnd = document.querySelector('.erp-mobile-shell-header')?.getBoundingClientRect().bottom ?? 0;
  const menuStart = document.querySelector('.erp-mobile-bottom-nav')?.getBoundingClientRect().top || window.innerHeight;
  const from = { x: GAP, y: Math.max(headerEnd, 0) + GAP };
  const right = document.documentElement.getBoundingClientRect().right - GAP - button.offsetWidth * zoom;
  const bottom = Math.min(menuStart, window.innerHeight) - GAP - button.offsetHeight * zoom;
  return { from, to: { x: Math.max(right, from.x), y: Math.max(bottom, from.y) } };
}

/** 범위 안으로 맞춰 놓고, 실제로 놓인 자리를 돌려준다. */
export function put(button: HTMLElement, { x, y }: Point): Point {
  const { from, to } = range(button);
  const spot = {
    x: Math.round(Math.max(from.x, Math.min(x, to.x))),
    y: Math.round(Math.max(from.y, Math.min(y, to.y))),
  };
  const zoom = uiZoom();
  button.style.left = `${spot.x / zoom}px`;
  button.style.top = `${spot.y / zoom}px`;
  button.style.bottom = 'auto';
  return spot;
}

/** + 단추를 덮으면 새 주문을 못 만든다. 겹친 만큼 위로 비켜 놓는다. */
export function putBeside(button: HTMLElement, wanted: Point): Point {
  const spot = put(button, wanted);
  const add = document.querySelector('.foms-shell-fab')?.getBoundingClientRect();
  if (!add?.width) return spot;
  const zoom = uiZoom();
  const [width, height] = [button.offsetWidth * zoom, button.offsetHeight * zoom];
  const isApart = spot.x + width + GAP <= add.left || spot.x >= add.right + GAP
    || spot.y + height + GAP <= add.top || spot.y >= add.bottom + GAP;
  return isApart ? spot : put(button, { x: spot.x, y: add.top - height - GAP });
}

/** 화면 크기가 달라져도 같은 쪽에 있도록, 놓일 수 있는 범위 안에서 어디쯤인지를 0~1 로 적는다. */
export function shareOf(button: HTMLElement, { x, y }: Point): Point {
  const { from, to } = range(button);
  return { x: (x - from.x) / (to.x - from.x || 1), y: (y - from.y) / (to.y - from.y || 1) };
}

export function pointAt(button: HTMLElement, share: Point): Point {
  const { from, to } = range(button);
  return { x: from.x + share.x * (to.x - from.x), y: from.y + share.y * (to.y - from.y) };
}

const keyOf = (userId: string) => `foms_my_tasks_button:${userId}`;

export function savedShare(userId: string): Point | null {
  try {
    const saved = JSON.parse(window.localStorage.getItem(keyOf(userId)) ?? 'null') as Partial<Point> | null;
    const { x, y } = saved ?? {};
    return typeof x === 'number' && typeof y === 'number' ? { x, y } : null;
  } catch (error) {
    console.warn('my tasks button spot not read', error);
    return null;
  }
}

export function saveShare(userId: string, share: Point): void {
  try {
    window.localStorage.setItem(keyOf(userId), JSON.stringify(share));
  } catch (error) {
    console.warn('my tasks button spot not saved', error);
  }
}
