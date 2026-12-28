/** 도면 카드의 담당 칸 · 까닭 말풍선 · '어제부터 내 작업' 단추를 시작한다. */

import { offer } from '../../shell/hub';
import { root } from '../lib/home';
import { type Claim, board } from '../lib/links';
import { josa } from './claim-block';
import { drawSpecial, drawTag, heldButton, recheck, setMarkAttrs } from './claim-cells';
import { heldNote, sinceAt, sinceText } from './claim-dates';
import { clickedChip, closePopup, focusOnArrival } from './claim-mine';
import { hasOpenWhy, hideWhy, showNotice, toggleWhy } from './claim-why';

function onClick(event: MouseEvent): void {
  const { target } = event;
  if (!(target instanceof Element)) return;
  const locked = target.closest('[data-pp-why]');
  if (locked) {
    toggleWhy(locked);
    return;
  }
  if (clickedChip(target, event)) return;
  if (!target.closest('.pp-why')) hideWhy();
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Escape') return;
  hideWhy();
  closePopup();
}

export function startClaim(): void {
  if (board()?.root !== root) return;
  focusOnArrival();
  root.addEventListener('click', onClick);
  root.addEventListener('keydown', onKeydown);
  offer<Claim>('FomsPartsClaim', {
    special: drawSpecial, held: heldButton, renderTag: drawTag, setMarkAttrs, busy: hasOpenWhy, recheck, heldNote, sinceAt, sinceText, josa, notice: showNotice,
  });
}
