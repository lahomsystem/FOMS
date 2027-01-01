/** 나눠 시공하는 주문의 작업 시트에서 날마다 제작 완료하거나 완료를 취소한다. */

import { attr } from '../lib/dom';
import { sheetRoot } from '../lib/sheet-root';
import { askAndSave, say } from './save';

const DATE = 'data-foms-sheet-date';
/** 단추를 이미 맡은 시트. 두 번 맡으면 한 번 눌러 두 번 저장된다. */
const STARTED = 'data-foms-sheet-date-bound';

function onClick(event: MouseEvent): void {
  const button = (event.target as Element).closest<HTMLButtonElement>(`[${DATE}]`);
  if (!button) return;
  event.preventDefault();
  if (attr(button, 'aria-disabled') === 'true') say(attr(button, 'data-foms-sheet-date-why'), true);
  else askAndSave(button, 'date-done', { date: attr(button, DATE), done: attr(button, 'data-done') === '1' });
}

export function startSheetDate(): void {
  if (!sheetRoot || sheetRoot.hasAttribute(STARTED)) return;
  sheetRoot.setAttribute(STARTED, '1');
  sheetRoot.addEventListener('click', onClick);
}
