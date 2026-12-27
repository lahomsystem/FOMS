/**
 * 단추를 누른 뒤의 알림 글을 누른 카드 가까이에 띄운다.
 * 자리는 누를 때 재 둔다. 저장이 끝나면 그 카드가 판에서 빠질 수 있다.
 */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { pageZoom } from '../../shell/zoom';
import { root } from '../lib/home';

interface Pressed {
  el: HTMLElement;
  /** 카드 안의 단추인지. 아니면 판 머리의 단추다. */
  onCard: boolean;
  rect: DOMRect;
  scrollX: number;
  scrollY: number;
}

type Spot = Pick<DOMRect, 'left' | 'width' | 'bottom'>;

const HIDE_MS = 6000;

let last: Pressed | null = null;
/** 여기서 자리를 잡아 준 글. 다른 곳이 쓴 글과 가른다. */
let said: string | null = null;
let timer = 0;
let watch: MutationObserver | null = null;

const px = (value: number): string => `${Math.round(value / pageZoom())}px`;

function viewing(): boolean {
  const viewer = root.querySelector<HTMLElement>('[data-pp-viewer]');
  return viewer !== null && !viewer.hidden;
}

const reset = (box: Element): void => box.classList.remove('is-near', 'is-below', 'is-out');

const shown = (el: HTMLElement): boolean => document.contains(el) && el.offsetParent !== null;

function remember(event: Event): void {
  const button = (event.target as Element).closest<HTMLElement>('[data-pp-act]');
  if (!button || button.closest('[data-pp-modal]')) return;
  const card = button.closest<HTMLElement>('[data-pp-card], [data-pp-away]');
  const el = card?.querySelector<HTMLElement>('.pp-img') ?? card ?? button;
  last = { el, onCard: card !== null, rect: el.getBoundingClientRect(), scrollX: window.scrollX, scrollY: window.scrollY };
}

/** 누른 단추가 숨었을 때 그 단추가 있던 자리. 그사이 화면이 굴렀으면 그만큼 옮긴다. */
function oldSpot({ rect, scrollX, scrollY }: Pressed): Spot {
  return { left: rect.left - (window.scrollX - scrollX), width: rect.width, bottom: rect.bottom - (window.scrollY - scrollY) };
}

function unwatch(): void {
  watch?.disconnect();
  watch = null;
}

/** 그사이 다른 글로 바뀌었으면 숨기지 않는다. */
function hideLater(box: Element): void {
  timer = window.setTimeout(() => {
    unwatch();
    if (box.textContent === said) box.classList.add('is-out');
  }, HIDE_MS);
}

/**
 * 누른 카드가 나중에 빠지면 아래 가운데로 옮긴다. 그 자리에 들어온 다른 카드의 글로 읽히지 않게 한다.
 * 글이 떠 있는 동안 다른 단추를 누르면 그때부터는 새로 누른 것을 본다.
 */
function follow(box: Element): void {
  if (!last?.onCard) return;
  watch = new MutationObserver(() => {
    if (box.textContent !== said) {
      unwatch();
    } else if (last && !shown(last.el)) {
      unwatch();
      box.classList.remove('is-near', 'is-below');
    }
  });
  watch.observe(root, { childList: true, subtree: true });
}

function putAt(box: HTMLElement, spot: Spot, onCard: boolean): void {
  const high = window.innerHeight || 720;
  // 카드에서는 위 막대 아래와 화면 안에 들어오게 한다.
  const y = onCard ? Math.min(Math.max(spot.bottom - 8, 170), high - 16) : Math.min(spot.bottom + 8, high - 80);
  box.style.setProperty('--pp-near-x', px(spot.left + spot.width / 2));
  box.style.setProperty('--pp-near-y', px(y));
  box.style.setProperty('--pp-near-w', px(Math.max(spot.width - 12, 240)));
}

function spotOf(pressed: Pressed | null): Spot | null {
  if (!pressed) return null;
  return shown(pressed.el) ? pressed.el.getBoundingClientRect() : oldSpot(pressed);
}

/** 알림 칸에 글을 쓴 바로 뒤에 부른다. */
function place(box: HTMLElement): void {
  window.clearTimeout(timer);
  unwatch();
  if (last?.onCard && !shown(last.el)) {
    reset(box);
    said = box.textContent;
    hideLater(box);
    return;
  }
  const spot = spotOf(last);
  if (!last || !box.textContent || !spot?.width || viewing()) {
    said = null;
    reset(box);
    return;
  }
  putAt(box, spot, last.onCard);
  said = box.textContent;
  box.classList.remove('is-out');
  box.classList.add('is-near');
  box.classList.toggle('is-below', !last.onCard);
  hideLater(box);
  follow(box);
}

/** 다른 부품이 알림 칸에 글을 쓰면 아래 가운데로 되돌린다. */
function watchOthers(box: Element): MutationObserver {
  const others = new MutationObserver(() => {
    if (box.textContent === said) return;
    said = null;
    reset(box);
  });
  others.observe(box, { childList: true, characterData: true, subtree: true });
  return others;
}

/** 카드를 저장하는 부품보다 먼저 시작한다. 그래야 누른 카드를 먼저 잰다. */
export function startNear(): void {
  root.addEventListener('click', remember, true);
  const box = root.querySelector('[data-foms-home-status]');
  const others = box && watchOthers(box);
  stopWhenRemoved(root, [unwatch, () => window.clearTimeout(timer), () => others?.disconnect()]);
  offer('FomsPartsNear', place);
}
