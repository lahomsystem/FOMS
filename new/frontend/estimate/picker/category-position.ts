/** 분류별 고르기 창의 자리. 넓은 화면에서는 단추 아래나 위에 붙이고, 좁은 화면은 CSS 에 맡긴다. */
import { isNarrow } from './shell';

const MARGIN = 8;
const GAP = 4;
const MIN_HEIGHT = 120;
const PREFERRED_MAX = 420;

interface Height {
  top: number;
  maxHeight: number;
  above: boolean;
}

function roomAbove(button: DOMRect, preferred: number, space: number): Height {
  const maxHeight = Math.min(preferred, Math.max(0, space));
  const top = button.top - GAP - maxHeight;
  if (top >= MARGIN) return { top, maxHeight, above: true };
  return { top: MARGIN, maxHeight: Math.min(preferred, button.top - GAP - MARGIN), above: true };
}

function heightFor(button: DOMRect): Height {
  const viewport = window.innerHeight;
  const preferred = Math.min(viewport * 0.6, PREFERRED_MAX);
  const below = viewport - button.bottom - GAP - MARGIN;
  const above = button.top - GAP - MARGIN;
  if ((below < MIN_HEIGHT && above > below) || (above > below && below < preferred * 0.45)) {
    return roomAbove(button, preferred, above);
  }
  const top = button.bottom + GAP;
  let maxHeight = Math.min(preferred, Math.max(0, below));
  if (top + maxHeight > viewport - MARGIN) maxHeight = viewport - MARGIN - top;
  if (maxHeight < MIN_HEIGHT && above > below) {
    const higher = Math.min(preferred, above);
    return { top: Math.max(MARGIN, button.top - GAP - higher), maxHeight: higher, above: true };
  }
  return { top, maxHeight, above: false };
}

export function placePanel(panel: HTMLElement, trigger: HTMLElement): void {
  if (isNarrow()) {
    Object.assign(panel.style, { left: '', top: '', width: '', maxHeight: '' });
    panel.classList.remove('wd-cat-panel--above');
    return;
  }
  const button = trigger.getBoundingClientRect();
  const width = Math.max(button.width, 260);
  const left = Math.max(MARGIN, Math.min(button.left, window.innerWidth - width - MARGIN));
  const { top, maxHeight, above } = heightFor(button);
  // 화면 크기 배율: 위 셈은 보이는 px 이고 style 에 적는 값은 배율 전 px 다.
  const { fomsUiZoom } = window as Window & { fomsUiZoom?: () => number };
  const zoom = fomsUiZoom ? fomsUiZoom() : 1;
  panel.style.width = `${width / zoom}px`;
  panel.style.left = `${left / zoom}px`;
  panel.style.top = `${top / zoom}px`;
  panel.style.maxHeight = `${Math.max(0, maxHeight) / zoom}px`;
  panel.classList.toggle('wd-cat-panel--above', above);
}

function scrollsInside(node: Element): boolean {
  const { overflowY, overflowX } = window.getComputedStyle(node);
  return [overflowY, overflowX].some((value) => /(auto|scroll|overlay)/.test(value));
}

/** 단추를 담은 칸이나 화면이 굴러가면 창도 따라간다. 돌려준 것을 부르면 그만 따라간다. */
export function followScroll(trigger: HTMLElement, move: () => void): () => void {
  const targets: (Element | Window)[] = [];
  for (let node = trigger.parentElement; node && node !== document.documentElement; node = node.parentElement) {
    if (scrollsInside(node)) targets.push(node);
  }
  targets.push(window);
  targets.forEach((target) => target.addEventListener('scroll', move, { passive: true }));
  return () => targets.forEach((target) => target.removeEventListener('scroll', move));
}
