/** 작업 시트에서 공정 칸을 눌러 완료하거나 완료를 취소한다. */

import { attr } from '../lib/dom';
import { type SheetParts, sheetParts } from '../lib/sheet-links';
import { T } from '../lib/words';
import { write } from '../lib/write';
import { isDone, showComplete, stepButtons, stepName } from './complete';
import { failText, noteConnection, savedText, say, type Sheet, whenText } from './sheet';

/** 확인 창에서 [완료]를 누른 칸. 다시 묻지 않는다. */
const ASKED = 'data-foms-sheet-asked';

interface Step {
  key: string;
  done?: boolean;
  by_name?: string | null;
  at?: string | null;
}

interface Answer {
  data?: { steps?: Step[]; complete_ready?: boolean } | null;
}

function setDone(button: HTMLElement, done: boolean): void {
  button.classList.toggle('is-done', done);
  button.setAttribute('aria-pressed', String(done));
}

/** 완료한 칸에는 누가 언제 했는지를, 지금 할 칸에는 '지금 여기' 를 적는다. 도면마다 완료하는 공정은 서버가 적은 글을 둔다. */
function showNote({ net }: Sheet, button: HTMLElement, { done, by_name: name, at }: Step, isNow: boolean): void {
  const note = button.querySelector('[data-foms-sheet-step-meta]');
  if (!note || note.hasAttribute('data-foms-sheet-cardnote')) return;
  if (done) note.textContent = [(name || '').trim(), whenText(at)].filter(Boolean).join(' · ');
  else note.textContent = isNow && net ? T('지금 여기') : '';
}

function showSteps(sheet: Sheet, steps: Step[], ready?: boolean): void {
  const buttons = stepButtons(sheet);
  const shown = steps.filter(({ key }) => buttons.some((button) => attr(button, 'data-foms-sheet-step') === key));
  const now = sheet.inProduction ? shown.find(({ done }) => !done) : undefined;
  for (const step of shown) {
    const button = buttons.find((one) => attr(one, 'data-foms-sheet-step') === step.key) as HTMLElement;
    setDone(button, Boolean(step.done));
    button.classList.toggle('is-now', step === now);
    showNote(sheet, button, step, step === now);
  }
  if (sheet.stepCount) sheet.stepCount.textContent = `${shown.filter(({ done }) => done).length}/${steps.length}`;
  showComplete(sheet, ready);
}

async function save(sheet: Sheet, button: HTMLButtonElement, done: boolean, parts: SheetParts | null): Promise<void> {
  button.disabled = true;
  say(sheet, '저장하는 중…');
  const url = `/api/orders/${encodeURIComponent(sheet.orderId)}/production/steps`;
  const result = await write<Answer>(url, { key: attr(button, 'data-foms-sheet-step'), done }, '서버 응답을 읽지 못했어요.');
  button.disabled = false;
  noteConnection(sheet, result);
  if (!result.ok) {
    say(sheet, parts?.refused(sheet.page, result) ? '' : failText(result), 'bad');
    return;
  }
  const answer = result.data.data || {};
  parts?.render(sheet.page, answer);
  if (answer.steps?.length) showSteps(sheet, answer.steps, answer.complete_ready);
  else {
    setDone(button, done);
    showComplete(sheet);
  }
  say(sheet, savedText(sheet, `${stepName(button)}${done ? ' 완료했어요' : ' 완료 취소했어요'}`.trim()), 'ok');
}

export function toggleStep(sheet: Sheet, button: HTMLButtonElement): void {
  if (button.disabled) return;
  // 도면마다 완료하는 직원의 칸은 잠겨 있다. 까닭만 알려 준다.
  if (button.getAttribute('aria-disabled') === 'true') {
    const locked = sheet.page.querySelector('[data-foms-sheet-steps-locked]');
    say(sheet, locked?.textContent?.trim() || '공정은 도면에서 작업해요', 'bad');
    return;
  }
  const done = !isDone(button);
  const parts = sheetParts();
  if (parts && !button.hasAttribute(ASKED)) {
    parts.beforeToggle(sheet.page, button, done, () => {
      button.setAttribute(ASKED, '');
      toggleStep(sheet, button);
    });
    return;
  }
  button.removeAttribute(ASKED);
  void save(sheet, button, done, parts);
}
