/** 작업 시트의 [제작 완료] 단추. 회색일 때 누르면 저장하지 않고 남은 공정을 알려 준다. */

import { readText } from '../lib/dom';
import { sheetParts } from '../lib/sheet-links';
import { T } from '../lib/words';
import { say, type Sheet } from './sheet';

const BUTTON = 'foms-prod-page__btn';

export const stepButtons = ({ page }: Sheet): HTMLButtonElement[] => Array.from(page.querySelectorAll<HTMLButtonElement>('[data-foms-sheet-step]'));
export const stepName = (button: Element): string => readText(button, 'span');
export const isDone = (button: Element): boolean => button.getAttribute('aria-pressed') === 'true';

function leftText(sheet: Sheet): string {
  const buttons = stepButtons(sheet);
  const names = (list: Element[]): string[] => list.map(stepName).filter(Boolean);
  const all = names(buttons);
  const left = names(buttons.filter((button) => !isDone(button)));
  const rule = T('공정 {n}칸({steps})을 모두 끝내야 제작 완료를 누를 수 있어요.', { n: all.length, steps: all.join(' · ') });
  return left.length ? `${rule} ${T('남은 공정: {steps}', { steps: left.join(' · ') })}` : rule;
}

/** 공정을 모두 완료했거나, 한 칸도 체크하지 않고 만드는 주문이다. */
function looksReady(sheet: Sheet): boolean {
  const done = stepButtons(sheet).map(isDone);
  return done.length > 0 && (done.every(Boolean) || !done.some(Boolean));
}

/** 제작 완료할 수 있는지는 서버가 정한다. 서버가 답하지 않았을 때만 칸을 보고 미리 보인다. */
export function showComplete(sheet: Sheet, serverSays?: boolean | null): void {
  const { complete } = sheet;
  if (!complete) return;
  const ready = typeof serverSays === 'boolean' ? serverSays : looksReady(sheet);
  // disabled 로 막으면 눌러도 까닭을 알려 줄 수 없다.
  if (ready) {
    complete.disabled = false;
    complete.removeAttribute('aria-disabled');
  } else complete.setAttribute('aria-disabled', 'true');
  complete.classList.toggle(`${BUTTON}--pri`, ready);
  complete.classList.toggle(`${BUTTON}--off`, !ready);
  const hint = complete.querySelector<HTMLElement>('[data-foms-sheet-complete-hint]');
  if (hint) hint.hidden = ready;
}

/** 제작 완료는 문서에서 듣는 다른 스크립트가 저장한다. 회색이면 거기까지 가지 않게 단추에서 멈춘다. */
export function explainWhenGray(sheet: Sheet): void {
  const { complete, page, status } = sheet;
  complete?.addEventListener('click', (event) => {
    if (complete.getAttribute('aria-disabled') !== 'true') return;
    event.preventDefault();
    event.stopPropagation();
    const parts = sheetParts();
    const why = parts?.why(page);
    if (why) parts?.showWhy(status, why);
    else say(sheet, leftText(sheet), 'bad');
  });
}
