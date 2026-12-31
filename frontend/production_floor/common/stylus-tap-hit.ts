/** 펜 끝이 닿은 자리에서 누를 단추를 찾는다. */

/** 단추 사이 틈에 떨어진 펜 끝을 이 거리(px) 안의 단추로 옮긴다. */
export const SNAP = 8;
/** 뗀 자리가 단추 밖이어도 이만큼(px)은 같은 단추로 본다. */
export const NEAR = 8;
/** 이보다 많이(px) 움직이면 끌기다. */
export const MOVE = 24;
/** 이보다 오래(ms) 대고 있으면 찍기가 아니다. */
export const HOLD = 1200;

const BUTTON = 'button, a[href], [role="button"], [role="tab"], summary, label, input[type="checkbox"], input[type="radio"]';
/** 그림을 그리는 칸과 글을 쓰는 칸은 펜 찍기로 바꾸지 않는다. */
const LEAVE = '[data-pp-v-zoom], [contenteditable="true"], [data-foms-pen-tap-off]';

export interface Aim {
  button: HTMLElement;
  /** 틈에 떨어져 옆 단추로 옮겼다. */
  snapped: boolean;
}

export const isLocked = (button: HTMLElement): boolean => (button as HTMLButtonElement).disabled === true;

export function buttonOf(target: EventTarget | null): HTMLElement | null {
  const button = target instanceof Element ? target.closest<HTMLElement>(BUTTON) : null;
  return !button || button.closest(LEAVE) || isLocked(button) ? null : button;
}

/** 점과 단추 상자 사이의 거리. 안이면 0 이다. */
export function distanceTo(button: HTMLElement, x: number, y: number): number {
  // 재시공 · AS 카드의 링크는 제 상자가 없어 카드로 잰다.
  const box = ((button.classList.contains('fph-rv__go') && button.parentElement) || button).getBoundingClientRect();
  if (!box.width || !box.height) return Infinity;
  return Math.hypot(Math.max(box.left - x, x - box.right, 0), Math.max(box.top - y, y - box.bottom, 0));
}

/** 둘레 여덟 쪽을 두 번 짚어 `reach` 안에서 가장 가까운 단추를 찾는다. */
export function nearest(x: number, y: number, reach: number): HTMLElement | null {
  let best: HTMLElement | null = null;
  let shortest = reach + 0.01;
  for (const step of [reach / 2, reach]) {
    for (const [right, down] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]] as const) {
      const button = buttonOf(document.elementFromPoint(x + right * step, y + down * step));
      const far = button ? distanceTo(button, x, y) : Infinity;
      if (far >= shortest) continue;
      best = button;
      shortest = far;
    }
  }
  return best;
}

export function aimAt(target: EventTarget | null, x: number, y: number): Aim | null {
  const button = buttonOf(target);
  if (button) return { button, snapped: false };
  const near = nearest(x, y, SNAP);
  return near && { button: near, snapped: true };
}

/** 잠긴 단추나 그림 칸, 글 칸 위다. 옆 단추로 옮기면 안 된다. */
export const isOffLimits = (target: EventTarget | null): boolean => (
  !buttonOf(target) && target instanceof Element && target.closest(`${BUTTON}, ${LEAVE}, input, textarea, select`) !== null);

/** 이 단추를 밀면 굴러갈 칸이 있는지. 화면에 고정된 창 안이고 그 사이에 넘치는 칸이 없으면 없다. */
export function canScroll(button: HTMLElement): boolean {
  for (let node: HTMLElement | null = button; node && node !== document.documentElement; node = node.parentElement) {
    const { overflowX, overflowY, position } = getComputedStyle(node);
    if (/auto|scroll/.test(overflowY) && node.scrollHeight > node.clientHeight) return true;
    if (/auto|scroll/.test(overflowX) && node.scrollWidth > node.clientWidth) return true;
    if (position === 'fixed') return false;
  }
  return true;
}
