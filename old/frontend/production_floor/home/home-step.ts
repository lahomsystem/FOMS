/** 내 공정 탭에서 공정을 고르고, 줄의 완료 단추로 공정을 끝낸다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { sheetParts, stepPanes } from '../lib/sheet-links';
import { write } from '../lib/write';
import { sayFailed, setStatus } from './home-page';

/** 마지막에 본 공정을 이 기기에 적어 두는 이름. */
const LAST_STEP = 'foms-prod-step-tab';

const stepOf = (tab: Element): string => attr(tab, 'data-foms-home-steptab');

/** 도면을 마저 완료할지 묻는 창이 떠 있는지. */
let asking = false;

export function rememberStep(step: string): void {
  try {
    window.localStorage.setItem(LAST_STEP, step);
  } catch {
    // 적어 두지 못해도 탭은 바뀐다.
  }
}

function showQueue(queue: HTMLElement, step: string): void {
  queue.hidden = attr(queue, 'data-foms-home-stepq') !== step;
  if (!queue.hidden) stepPanes()?.reveal(queue);
}

/** 모르는 공정이면 첫 탭을 고른다. */
export function selectStep(wanted: string): void {
  const tabs = Array.from(root.querySelectorAll('[data-foms-home-steptab]'));
  const chosen = tabs.find((tab) => stepOf(tab) === wanted) ?? tabs[0];
  if (!chosen) return;
  const step = stepOf(chosen);
  for (const tab of tabs) {
    const on = stepOf(tab) === step;
    tab.classList.toggle('is-on', on);
    tab.setAttribute('aria-selected', String(on));
  }
  for (const queue of root.querySelectorAll<HTMLElement>('[data-foms-home-stepq]')) showQueue(queue, step);
  rememberStep(step);
}

export function openLastStep(): void {
  let last = '';
  try {
    last = window.localStorage.getItem(LAST_STEP) ?? '';
  } catch {
    // 읽지 못하면 첫 탭을 연다.
  }
  selectStep(last);
}

async function saveStep(button: HTMLButtonElement): Promise<void> {
  button.disabled = true;
  setStatus('저장하는 중…');
  const url = `/api/orders/${encodeURIComponent(String(button.getAttribute('data-order-id')))}/production/steps`;
  const result = await write(url, { key: button.getAttribute('data-step-key'), done: true });
  if (!result.ok) {
    button.disabled = false;
    sayFailed(result, '처리하지 못했어요');
    return;
  }
  setStatus('끝냈어요. 다음 공정으로 옮겨요');
  window.location.reload(); // 줄과 숫자는 서버가 다시 그린다.
}

/** 확정 도면이 있는 주문만 먼저 한 번 묻는다. */
export function finishStep(button: HTMLButtonElement): void {
  if (button.disabled || asking) return;
  const sheet = sheetParts();
  if (!sheet || !button.hasAttribute('data-foms-sheet-parts')) {
    void saveStep(button);
    return;
  }
  asking = true;
  sheet.beforeToggle(button, button, true, () => {
    asking = false;
    if (button.isConnected) void saveStep(button);
  }, () => { asking = false; });
}
