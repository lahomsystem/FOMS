/** PC 손잡이와 서랍을 붙인다. */
import { refreshBoard, watchBoard } from '../lib/board';
import { HOLD_SAVED } from '../lib/live';
import { isCovered } from '../lib/overlays';
import { onSwap, watchPlace } from '../lib/place';
import { Drawer } from './drawer';

/** 여기를 누른 것은 서랍 바깥으로 치지 않는다: 처리 창 · 크게 보기 · 알림 글 · 날짜 고르는 칸. */
const STAYS = '.modal, .modal-backdrop, [role="dialog"], [role="alertdialog"], #global-image-viewer,'
  + ' .erp-pro-toast, .erp-toast-container, .foms-alpine-toast, .foms-inline-toast, .toast-container, .toast, .flatpickr-calendar';

type Windows = Window & {
  FOMSNotificationCenter?: { open?: () => void };
  FOMSRequestDrawer?: { isOpen?: () => boolean; close?: () => void };
};

function openAlerts(): void {
  // 같은 누름이 알림 창의 '바깥 누름'으로 잡히지 않게 한 박자 뒤에 연다.
  window.setTimeout(() => (window as Windows).FOMSNotificationCenter?.open?.(), 0);
}

/** 관리자에게는 도면팀 서랍도 있다. 자판으로 손잡이를 눌러도 두 서랍이 함께 열리지 않게 그쪽을 닫는다. */
function pressHandle(drawer: Drawer): void {
  if (!drawer.isOpen) (window as Windows).FOMSRequestDrawer?.close?.();
  drawer.toggle();
}

function press(drawer: Drawer, event: Event): void {
  const target = event.target as Element;
  const fold = target.closest('[data-mytask-fold]')?.getAttribute('data-mytask-fold');
  if (fold) {
    drawer.toggleFold(fold);
    return;
  }
  const name = target.closest('[data-mytask-desk]')?.getAttribute('data-mytask-desk');
  if (name === 'handle') pressHandle(drawer);
  else if (name === 'close') drawer.closeToHandle();
  else if (name === 'todo' || name === 'sched') drawer.show(name);
  else if (name === 'retry') void refreshBoard();
  else if (name === 'alerts') {
    event.preventDefault();
    drawer.close();
    openAlerts();
  }
}

/** 서랍 위에 뜬 것을 누르거나 닫는 중이면 서랍은 그대로 둔다. */
function isAbove(target: EventTarget | null): boolean {
  if (isCovered()) return true;
  if (!(target instanceof Element)) return false;
  return !target.isConnected || target.closest(STAYS) !== null;
}

/** 바깥 누름과 Esc 는 다른 화면 코드가 창을 닫기 전에 봐야 하므로 먼저(capture) 듣는다. */
function watchOutside(drawer: Drawer): void {
  document.addEventListener('click', (event) => {
    // 화면 코드가 대신 눌러 주는 것(파일 받기 따위)은 사람이 바깥을 누른 것이 아니다.
    if (!drawer.isOpen || !event.isTrusted || isAbove(event.target)) return;
    if (!event.composedPath().includes(drawer.element)) drawer.close();
  }, true);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && drawer.isOpen && !isAbove(event.target)) drawer.closeToHandle();
  }, true);
}

export function startDesk(root: HTMLElement): void {
  const drawer = new Drawer();
  drawer.element.addEventListener('click', (event) => press(drawer, event));
  watchOutside(drawer);
  onSwap(() => drawer.closeIfMoved());
  ['hidden.bs.modal', HOLD_SAVED].forEach((name) => document.addEventListener(name, () => drawer.takeFocus()));
  // 새 요청이 와서 그쪽이 저절로 열리면 이쪽은 닫는다.
  document.addEventListener('foms:dwrd-loaded', () => window.setTimeout(() => {
    if ((window as Windows).FOMSRequestDrawer?.isOpen?.()) drawer.close();
  }, 0));
  watchBoard(() => drawer.draw());
  watchPlace((place) => {
    if (place === 'desk') {
      root.append(drawer.element);
      drawer.draw();
    } else {
      drawer.close();
      drawer.element.remove();
    }
  });
}
