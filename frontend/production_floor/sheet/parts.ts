/** 작업 시트의 공정 칸. 공정을 완료하기 전에 살피고, 서버가 거절한 까닭과 저장한 결과를 보인다. */

import { reasonText } from '../../shell/api';
import { offer } from '../../shell/hub';
import { listen, whileShown } from '../common/while-shown';
import type { SheetParts } from '../lib/sheet-links';
import { forgetConfirm, keepConfirm, onConfirmKey, openConfirm, pressConfirm } from './parts-confirm';
import { renderLog, toggleLog } from './parts-log';
import { readSteps, showStepMessage, type StepData, updateSteps } from './parts-steps';
import { showWhy, whyNotComplete } from './parts-why';

const STEP = 'data-foms-sheet-step';
const LINE = 'data-foms-sheet-hand-after';

/** 공정 칸 아래에 까닭을 보일 거절. */
const STEP_REFUSALS = ['PART_USES_CARDS', 'STEP_SET_BY_CARDS', 'STEP_PER_SHEET'];

interface Refused {
  data?: { data?: { code?: string } | null; code?: string; error?: string; message?: string } | null;
  message?: string;
}

interface Saved extends StepData {
  steps?: ({ key: string; done?: boolean } | null)[] | null;
}

/** 도면마다 완료해야 하는 주문이면 보내지 않고 까닭만 보인다. 카드로 작업한 파트는 서버가 더 알맞은 까닭을 준다. */
function beforeToggle(page: HTMLElement, button: HTMLElement, done: boolean, go: () => void, no?: () => void): void {
  const steps = done ? readSteps(page) : null;
  const key = button.getAttribute(STEP) || button.getAttribute('data-step-key') || '';
  const stopped = steps?.per_sheet && !steps.parts?.[key]?.uses_cards && showStepMessage(page, steps.per_sheet);
  if (stopped) no?.();
  else go();
}

function refused(page: HTMLElement, result: unknown): boolean {
  const { data, message } = (result ?? {}) as Refused;
  const code = data?.data?.code || data?.code || '';
  return STEP_REFUSALS.includes(code) && showStepMessage(page, reasonText(data?.error) || data?.message || message);
}

/** 완료를 끈 공정은 칸을 숨기고, 서버가 그 자리에 그려 둔 보기 줄을 보인다. */
function showLines(page: HTMLElement, steps: NonNullable<Saved['steps']>): void {
  page.querySelectorAll<HTMLElement>(`[${LINE}]`).forEach((line) => {
    const key = line.getAttribute(LINE);
    const step = steps.find((one) => one?.key === key);
    const button = page.querySelector<HTMLElement>(`[${STEP}="${key}"]`);
    if (!step || step.done || !button) return;
    button.hidden = true;
    // 표시를 떼야 남은 공정을 셀 때 빠진다.
    button.removeAttribute(STEP);
    line.hidden = false;
  });
}

function render(page: HTMLElement, payload: unknown): void {
  const saved = (payload ?? {}) as Saved;
  // 공장 단추가 이 알림을 듣고 다시 그린다.
  page.dispatchEvent(new CustomEvent('foms:sheet-steps', { detail: saved }));
  showStepMessage(page);
  if (updateSteps(page, saved)) showLines(page, saved.steps ?? []);
}

function onClick({ target }: MouseEvent): void {
  if (!(target instanceof Element) || pressConfirm(target)) return;
  const button = target.closest('[data-foms-sheet-loglink]');
  const page = button?.closest('[data-foms-prod-sheet-page]');
  if (button && page) toggleLog(page, button);
}

export function startSheetParts(): void {
  keepConfirm();
  whileShown([listen(document, 'click', onClick), listen(document, 'keydown', onConfirmKey), forgetConfirm]);
  offer<SheetParts>('FomsSheetParts', {
    beforeToggle, refused, render, why: whyNotComplete, showWhy, renderLog, confirm: openConfirm,
  }, { forOldScripts: true });
}
