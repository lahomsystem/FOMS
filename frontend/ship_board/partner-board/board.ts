/** 협력사 희망 판에서 누른 것을 받는다. */
import type { Presses } from '../lib/listen';
import { listenOnDocument, pressFirst } from '../lib/listen';
import { canSet } from './chip';
import { revert } from './confirm';
import { DRAGS } from './drag';
import { restoreFold, toggleFold } from './fold';
import { closePop, openPop } from './popup';

/** 지난 기록을 편다. */
function toggleLog(button: Element): void {
  const open = button.closest('[data-prb-log]')?.classList.toggle('is-open');
  button.setAttribute('aria-expanded', String(Boolean(open)));
}

function showMore(button: Element): void {
  for (const row of document.querySelectorAll('[data-prb-more-row]')) row.classList.remove('d-none');
  button.remove();
}

const PRESSED: Presses = {
  '[data-prb-revert]': (button) => void revert(button),
  '[data-prb-fold]': toggleFold,
  '[data-prb-log-toggle]': toggleLog,
  '[data-prb-more]': showMore,
};

/** 주문 단추는 주문 화면으로 가는 링크이지만, 시공일을 정할 수 있는 사람에게는 고르기 창을 연다. */
function openChip(event: Event, target: Element): boolean {
  const chip = target.closest('[data-prb-chip]');
  if (!chip || !canSet()) return false;
  event.preventDefault();
  if (!chip.classList.contains('is-saving')) openPop(chip);
  return true;
}

/** 창이 열린 채 다른 날 칸을 누르면 창의 날짜만 그 날로 바꾼다. */
function moveToDay(target: Element): boolean {
  const date = document.querySelector<HTMLInputElement>('#prb-pop [data-prb-pop-date]');
  const cell = target.closest('[data-prb-cell]');
  if (!date || !cell) return false;
  date.value = cell.getAttribute('data-prb-cell') ?? '';
  date.dispatchEvent(new Event('change'));
  return true;
}

function onClick(event: Event): void {
  const { target } = event;
  if (!(target instanceof Element)) return;
  if (pressFirst(target, PRESSED) || openChip(event, target) || moveToDay(target)) return;
  if (!target.closest('#prb-pop, [data-prb-undo]')) closePop();
}

function onKey(event: KeyboardEvent): void {
  if (event.key === 'Escape') closePop();
  const head = event.target instanceof Element && event.target.closest('[data-prb-fold]');
  if (!head || (event.key !== 'Enter' && event.key !== ' ')) return;
  event.preventDefault();
  toggleFold(head);
}

export function startPartnerBoard(root: HTMLElement): void {
  listenOnDocument(root, { click: onClick, keydown: onKey, ...DRAGS }, [closePop]);
  restoreFold();
}
