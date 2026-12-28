/** 태블릿 가로의 시공 작업 화면을 움직인다. 시공 시작 · 완료 · AS 접수 단추는 PC 화면과 함께 쓰는 스크립트가 받는다. */

import { ask, offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { askFail } from './fail';
import { activateCard, applyCurrentRange, applyRange, RANGE_CHIP, revealActiveCard } from './panels';
import { mountGalleries, openViewer, SHEET_CHIP, STAGE, switchSheet } from './stage';

const TABLET = '(min-width: 992px) and (orientation: landscape) and (pointer: coarse)';
/** 태블릿 모습을 그리는 CSS 가 실렸음을 한 번 확인하면 화면을 옮겨도 다시 보지 않는다. */
const UI_READY = 'constructionTabletUiReady';
const SWAPPED = 'foms:main-content-swapped';
const ORDER_ID = 'data-order-id';

function tabletUiReady(): boolean {
  if (ask<boolean>(UI_READY)) return true;
  const ready = window.getComputedStyle(document.body).getPropertyValue('--foms-tablet-ui').trim() === 'ready';
  if (ready) offer(UI_READY, true);
  return ready;
}

/** 손가락으로 쓰는 넓은 가로 화면일 때만 움직인다. */
const isTablet = (): boolean => window.matchMedia(TABLET).matches && tabletUiReady();

/** 누르면 브라우저가 하던 일을 막고 대신 하는 일. */
const TAPS: [string, (target: HTMLElement) => void][] = [
  [RANGE_CHIP, applyRange],
  [`[data-cwork-fail][${ORDER_ID}]`, (button) => askFail(button.getAttribute(ORDER_ID))],
  [STAGE, openViewer],
  [SHEET_CHIP, switchSheet],
];

/** 집을 고른다. 처리 단추를 누른 것은 집을 고른 것이 아니다. */
function pickCard(root: HTMLElement, target: Element): void {
  if (target.closest('[data-cwork-fail], .erp-construction-action')) return;
  const card = target.closest(`.foms-cwork-card[${ORDER_ID}]`);
  if (card) activateCard(root, card.getAttribute(ORDER_ID));
}

function onClick(event: Event): void {
  if (!isTablet()) return;
  const target = event.target as Element;
  pickCard(event.currentTarget as HTMLElement, target);
  for (const [selector, act] of TAPS) {
    const tapped = target.closest<HTMLElement>(selector);
    if (!tapped) continue;
    event.preventDefault();
    act(tapped);
  }
}

/** 큰 도면은 그림이지만 단추처럼 키보드로도 연다. */
function onKey(event: KeyboardEvent): void {
  if (!isTablet() || (event.key !== 'Enter' && event.key !== ' ')) return;
  const stage = (event.target as Element).closest<HTMLElement>(STAGE);
  if (!stage) return;
  event.preventDefault();
  openViewer(stage);
}

/** 화면을 열 때마다 부른다. 작업 화면이 없는 첫 화면과 PC · 휴대폰 화면에서는 갤러리만 묶는다. */
export function bindTabletWork(root: HTMLElement): void {
  const refresh = (): void => {
    mountGalleries();
    applyCurrentRange(root);
    revealActiveCard(root);
  };
  root.addEventListener('click', onClick);
  root.addEventListener('keydown', onKey);
  // 화면은 그대로인 채 주문 상세만 갈아 끼워도 이 신호가 온다.
  stopWhenRemoved(root, [() => document.removeEventListener(SWAPPED, refresh)]);
  document.addEventListener(SWAPPED, refresh);
  refresh();
}
