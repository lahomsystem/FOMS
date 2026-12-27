/** PC 에서 누른 줄의 세부 창을 연다. 태블릿은 따로 여는 창이 있다. */
import type { Presses } from '../lib/listen';
import { listenOnDocument, pressFirst } from '../lib/listen';
import { closeDrawer, drawer, opened } from './drawer';
import { openDrawer } from './load';
import { save } from './save';

/** 넓은 화면을 마우스로 쓸 때만 연다. */
const PC = '(min-width: 992px) and (pointer: fine)';
const ROW = '#shipment-dashboard-table tr.shipment-row[data-order-id][data-foms-sheet-url]';
/** 줄 안에서 저마다 하는 일이 따로 있는 자리. */
const OWN_JOB = 'a, button, input, select, textarea, label, .shipment-edit-list, .shipment-site-extra-list, '
  + '[data-ship-worker-cell], .erp-ship-change, .col-resize-handle';
/** 바깥을 눌러도 창을 닫지 않는 자리. */
const KEEPS_OPEN = 'tr.shipment-row, .foms-ship-names, .modal, .dropdown-menu';
const STEPS: Partial<Record<string, number>> = { ArrowUp: -1, ArrowDown: 1 };

const IN_DRAWER: Presses = {
  '[data-pc-ship-close], [data-tablet-sheet-action="sheet-cancel"]': closeDrawer,
  '[data-tablet-sheet-action="shipment-save"]': (button) => void save(button),
};

const isPc = (): boolean => window.matchMedia(PC).matches;

const hasSelection = (): boolean => Boolean(window.getSelection()?.toString().trim());

function pressRow(row: HTMLElement): void {
  if (row === opened.row) closeDrawer();
  else openDrawer(row);
}

function onClick({ target }: Event): void {
  if (!isPc() || !(target instanceof Element)) return;
  if (drawer()?.contains(target)) {
    pressFirst(target, IN_DRAWER);
    return;
  }
  const row = target.closest<HTMLElement>(ROW);
  if (row) {
    if (!target.closest(OWN_JOB) && !hasSelection()) pressRow(row);
  } else if (opened.row && !target.closest(KEEPS_OPEN)) closeDrawer();
}

const isWriting = (): boolean => Boolean(document.activeElement?.closest('input, textarea, select, [contenteditable="true"]'));

/** 위아래 화살표로 앞뒤 줄의 세부를 본다. */
function moveBy(step: number, event: KeyboardEvent): void {
  const rows: (HTMLElement | null)[] = Array.from(document.querySelectorAll<HTMLElement>(ROW));
  const next = rows[rows.indexOf(opened.row) + step];
  if (!next) return;
  event.preventDefault();
  openDrawer(next);
  next.scrollIntoView({ block: 'nearest' });
}

function onKey(event: KeyboardEvent): void {
  if (!opened.row || !isPc()) return;
  if (event.key === 'Escape') {
    closeDrawer();
    return;
  }
  const step = STEPS[event.key];
  if (step && !isWriting()) moveBy(step, event);
}

/** 연 줄이 화면에서 사라졌으면 창도 닫는다. */
function closeIfGone(): void {
  if (opened.row && !opened.row.isConnected) closeDrawer();
}

const SWAPPED = 'foms:erp-shell-fragment-swapped';

/** 줄은 다시 그려지고 창은 화면 밖에 붙으므로 문서에서 듣는다. */
export function startSideSheet(root: HTMLElement): void {
  document.addEventListener(SWAPPED, closeIfGone);
  listenOnDocument(root, { click: onClick, keydown: onKey }, [
    closeIfGone,
    () => document.removeEventListener(SWAPPED, closeIfGone),
  ]);
}
