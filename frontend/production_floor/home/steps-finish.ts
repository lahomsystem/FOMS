/** 판의 큰 완료 단추. 저장하면 다음 주문의 판으로 넘어간다. */

import { attr, readText } from '../lib/dom';
import { root } from '../lib/home';
import { sheetParts } from '../lib/sheet-links';
import { T } from '../lib/words';
import { openAddress, orderHref, rowHref, rowOf } from './steps-row';
import { failText, saveStep, shared } from './steps-shared';
import { showUndo, UNDO_MS } from './steps-undo';

/** 새 화면이 뜬 뒤 완료 단추를 잠그는 시간. 두 번 누른 것이 다음 주문을 완료하지 않게 한다. */
const LOCK_MS = 600;

/** 저장했는데 화면이 바뀌지 않으면 단추를 다시 푸는 시간. */
const GIVE_UP_MS = 10000;

/** 도면을 마저 완료할지 묻는 창이 떠 있는지. */
let asking = false;

interface Job {
  id: string;
  key: string;
  name: string;
  label: string;
  /** 완료한 뒤 고를 주문. */
  next: string;
  /** 판에서 저장 사정을 적는 줄. */
  line: Element | null;
}

/** 잠긴 동안 누른 것도 알아야 해서 `disabled` 로 막지 않는다. */
function setLocked(locked: boolean): void {
  for (const button of root.querySelectorAll('[data-foms-step-finish]')) {
    button.classList.toggle('is-wait', locked);
    if (locked) button.setAttribute('aria-disabled', 'true');
    else button.removeAttribute('aria-disabled');
  }
}

function lockForAWhile(): void {
  shared.lockedUntil = Date.now() + LOCK_MS;
  holdLock();
}

function holdLock(): void {
  setLocked(true);
  window.clearTimeout(shared.lockTimer);
  shared.lockTimer = window.setTimeout(() => shared.screen?.releaseLock(), Math.max(0, shared.lockedUntil - Date.now()));
}

export function releaseLock(): void {
  if (Date.now() < shared.lockedUntil) holdLock();
  else if (!shared.saving && !shared.leaving) setLocked(false);
}

/** 완료를 저장하고 막 뜬 화면이면 잠깐 잠근다. */
export function lockAfterSave(): void {
  if (!shared.leaving) return;
  shared.leaving = false;
  lockForAWhile();
}

function note({ line }: Job, text: string, bad = false): void {
  if (!line) return;
  line.textContent = text;
  line.classList.toggle('is-bad', bad);
}

async function save(job: Job): Promise<void> {
  shared.saving = true;
  setLocked(true);
  note(job, T('저장하는 중…'));
  const result = await saveStep(job, true);
  shared.saving = false;
  if (!result.ok) {
    setLocked(false);
    note(job, failText(result), true);
    return;
  }
  note(job, '');
  const { id, key, name, label } = job;
  shared.undo = { id, key, name, label, until: Date.now() + UNDO_MS, busy: false, error: '' };
  shared.leaving = true;
  showUndo();
  openAddress(rowHref(rowOf(job.next)) || orderHref());
  window.setTimeout(() => {
    if (!root.isConnected) return;
    shared.leaving = false;
    setLocked(false);
  }, GIVE_UP_MS);
}

function jobOf(button: Element): Job {
  const pane = button.closest('[data-foms-step-pane]');
  return {
    id: attr(button, 'data-order-id'),
    key: attr(button, 'data-step-key'),
    name: pane ? readText(pane, '[data-foms-step-name]') : '',
    label: attr(button, 'data-step-label'),
    next: attr(button, 'data-next-order'),
    line: pane?.querySelector('[data-foms-sheet-status]') ?? null,
  };
}

/** 확정 도면이 있는 주문만 먼저 한 번 묻는다. */
export function finishPane(button: HTMLElement): void {
  if (shared.saving || shared.leaving || asking) return;
  if (Date.now() < shared.lockedUntil) {
    lockForAWhile();
    return;
  }
  const job = jobOf(button);
  const sheet = sheetParts();
  if (!sheet || !button.hasAttribute('data-foms-sheet-parts')) {
    void save(job);
    return;
  }
  const answered = (yes: boolean) => (): void => {
    asking = false;
    if (yes && button.isConnected) void save(job);
  };
  asking = true;
  sheet.beforeToggle(button, button, true, answered(true), answered(false));
}
