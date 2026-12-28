/**
 * 태블릿 작업실의 카드 모음을 켠다. 문서마다 한 번만 돌고, 화면을 갈아 끼우면 고르던 것을 비우고 카드 크기를 다시 입힌다.
 *
 * 옛 스크립트가 남은 탭에서는 그것이 새 화면도 맡으므로 여기서는 쉰다. 그래서 켠 표시를 옛 이름 그대로 남긴다.
 */
import { ask, offer } from '../../shell/hub';
import { exitSelectMode, pressBulkAssign } from './tablet-gallery-pick';
import { bindPress, resetPress } from './tablet-gallery-press';
import { closestOf, isTabletLandscape, onScreenChange } from './tablet-gallery-screen';
import { SEND_BUTTON, sendSheets } from './tablet-gallery-send';
import { chooseSize, SIZE_BUTTON, syncSize } from './tablet-gallery-size';

const BOUND = '__FOMS_DRAWING_GALLERY_BOUND';

/** 누른 자리에 맞는 일. 없으면 다른 스크립트의 몫이다. */
function workOf(e: Event): (() => void) | null {
  const sizeButton = closestOf(e, SIZE_BUTTON);
  if (sizeButton) return () => chooseSize(sizeButton);
  if (closestOf(e, '[data-foms-drawing-bulk-assign]')) return pressBulkAssign;
  const sendButton = closestOf<HTMLButtonElement>(e, SEND_BUTTON);
  if (sendButton && !sendButton.disabled) return () => { void sendSheets(sendButton); };
  return null;
}

function onClick(e: Event): void {
  const work = workOf(e);
  if (!work) return;
  e.preventDefault();
  work();
}

/** 차례나 거르기를 바꾸면 바로 조회한다. */
function onChange(e: Event): void {
  closestOf(e, '.foms-drawing-workshop__autofilter')?.closest('form')?.submit();
}

function start(): void {
  bindPress();
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
  onScreenChange(() => { if (!isTabletLandscape()) exitSelectMode(); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', syncSize);
  else syncSize();
  document.addEventListener('foms:erp-shell-fragment-swapped', () => {
    resetPress();
    exitSelectMode();
    syncSize();
  });
}

if (!ask(BOUND)) {
  offer(BOUND, true, { forOldScripts: true });
  start();
}
