/** 도면 카드의 확인 창에 글과 단추를 그린다. */

import { attr, el } from '../lib/dom';
import type { ModalPlan, Pending, ReadyFactory } from '../lib/links';
import { box, closeButton, lockRun, nextTurn, part, parts, runButton, setText } from './modal-box';
import { drawChoices, showDirect } from './modal-choices';
import { customerOf } from './modal-item';

/** 같은 창이 이어서 물을 때 실행 단추를 막아 두는 시간. 장갑 낀 손으로 두 번 눌러도 넘어가지 않는다. */
const LOCK_MS = 800;

const BODY = '[data-pp-modal-body]';
const ERROR = '[data-pp-modal-err]';

function fillRun({ tone, run, locked }: ModalPlan): void {
  const node = runButton();
  node.className = `foms-prod-change-modal__btn pp-mbtn pp-mgo pp-mgo--${tone}`;
  node.textContent = run || '';
  node.hidden = !run;
  lockRun(Boolean(locked));
}

export function fill(plan: ModalPlan, items: Node[], body?: string): void {
  nextTurn();
  box.classList.remove('is-lost');
  part('[data-pp-modal-title]').textContent = plan.title;
  part('[data-pp-modal-count]').textContent = items.length ? `${items.length}장` : '';
  setText('[data-pp-modal-note]', plan.note);
  setText(BODY, body);
  part(ERROR).hidden = true;
  const list = part('[data-pp-modal-list]');
  list.textContent = '';
  list.append(...items);
  list.hidden = !items.length;
  fillRun(plan);
  closeButton().textContent = plan.closeText || '닫기';
  showDirect(Boolean(plan.direct));
  drawChoices(plan);
  box.classList.toggle('is-many', items.length > 1);
}

/** 저장하는 동안 창의 단추를 모두 막는다. */
export function setBusy(busy: boolean, runText?: string): void {
  const run = runButton();
  const others = parts<HTMLButtonElement>('[data-pp-choice], [data-pp-direct], [data-pp-finish]');
  for (const node of [run, closeButton(), ...others]) node.disabled = busy;
  run.textContent = busy ? '저장하는 중…' : runText ?? '';
}

export function showError(text: string): void {
  const node = part(ERROR);
  node.textContent = text;
  node.hidden = false;
}

/** 그사이 바뀌어 저장할 수 없다. 까닭과 지금 모습을 보이고 [닫기]만 남긴다. */
export function showLost(text: string, now: string): void {
  box.classList.add('is-lost');
  showError(text);
  const change = part('.foms-prod-change-modal__alert') as HTMLElement | null;
  if (change && now) {
    change.className = 'foms-prod-change-modal__alert pp-al--now';
    change.textContent = '';
    change.append(el('span', 'foms-prod-change-modal__alert-label', now));
  }
  runButton().hidden = true;
  showDirect(false);
  drawChoices({});
  setText(BODY, '');
  closeButton().textContent = '닫기';
  closeButton().focus();
}

function sheetsText(card: HTMLElement, sheets: number | string): string {
  // 도면이 없는 주문의 카드는 장수를 말하지 않는다.
  const count = attr(card, 'data-order-card') === '1' ? '' : `도면 ${sheets}장이 `;
  return `${count}모두 완료됐어요. 제작 완료하면 시공 대기로 넘어가요.`;
}

/** 검수의 마지막 장을 끝낸 뒤 같은 창에서 제작 완료를 묻는다. 공장이 나뉜 주문은 `sheets` 에 그 공장이 온다. */
export function askComplete(card: HTMLElement, sheets: number | string | Omit<ReadyFactory, 'factory'>, pending: Pending): void {
  const factory = sheets && typeof sheets === 'object' ? sheets : null;
  const title = `${factory ? `${factory.label} ` : ''}제작 완료할까요?`;
  const text = factory ? factory.message : sheetsText(card, sheets as number | string);
  fill({ title, run: pending.run, tone: 'done', closeText: '나중에' }, [], `${customerOf(card)} #${attr(card, 'data-order-id')} · ${text}`);
  lockRun(true);
  pending.locked = true;
  window.setTimeout(() => {
    pending.locked = false;
    lockRun(false);
  }, LOCK_MS);
  closeButton().focus();
}
