/** 두 공장이 섞인 주문의 작업 시트에서 공장마다 제작 완료하거나 완료를 취소한다. */

import { attr } from '../lib/dom';
import { sheetRoot } from '../lib/sheet-root';
import { askAndSave, say } from './save';

const FACTORY = 'data-foms-sheet-factory';
const WHY = 'data-foms-sheet-factory-why';
const REOPEN = 'data-foms-sheet-reopen';
/** 단추를 이미 맡은 시트. 두 번 맡으면 한 번 눌러 두 번 저장된다. */
const STARTED = 'data-foms-sheet-factory-bound';

/** 공정을 저장한 답에 실려 오는 공장마다의 상태. `why` 는 아직 완료할 수 없는 까닭이다. */
type Factories = Record<string, { ready?: boolean; why?: string } | undefined>;

/** 공정을 체크하면 [N공장 제작 완료]의 색과 회색인 까닭을 바꾼다. */
function showReady(root: HTMLElement, factories: Factories): void {
  root.querySelectorAll(`[${FACTORY}][data-done="1"]`).forEach((button) => {
    const factory = factories[attr(button, FACTORY)];
    if (!factory) return;
    const ready = !!factory.ready;
    button.classList.toggle('foms-prod-page__btn--pri', ready);
    button.classList.toggle('foms-prod-page__btn--off', !ready);
    if (ready) {
      button.removeAttribute('aria-disabled');
      button.removeAttribute(WHY);
    } else {
      button.setAttribute('aria-disabled', 'true');
      button.setAttribute(WHY, factory.why || '');
    }
  });
}

function finish(button: HTMLButtonElement): void {
  if (attr(button, 'aria-disabled') === 'true') say(attr(button, WHY), true);
  else askAndSave(button, 'factory-done', { factory: Number(attr(button, FACTORY)), done: attr(button, 'data-done') === '1' });
}

/** 제작완료 단계의 주문에서 한 공장만 완료를 취소한다. */
const reopen = (button: HTMLButtonElement): void => askAndSave(button, 'uncomplete', { factories: [Number(attr(button, REOPEN))] });

function onClick(event: MouseEvent): void {
  const button = (event.target as Element).closest<HTMLButtonElement>(`[${FACTORY}], [${REOPEN}]`);
  if (!button) return;
  event.preventDefault();
  if (button.hasAttribute(FACTORY)) finish(button);
  else reopen(button);
}

export function startSheetFactory(): void {
  const root = sheetRoot;
  if (!root || root.hasAttribute(STARTED)) return;
  root.setAttribute(STARTED, '1');
  root.addEventListener('foms:sheet-steps', (event) => {
    showReady(root, (event as CustomEvent<{ factories?: Factories } | null>).detail?.factories ?? {});
  });
  root.addEventListener('click', onClick);
}
