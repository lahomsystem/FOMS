/** 희망 주문을 끌어 다른 날에 놓는다. 놓기만으로는 저장하지 않고 고르기 창을 연다. */
import { canSet } from './chip';
import { openPop } from './popup';

let dragId: string | null = null;

const near = ({ target }: Event, selector: string): Element | null => (target instanceof Element ? target.closest(selector) : null);

function onDragStart(event: DragEvent): void {
  const chip = near(event, '[data-prb-chip]');
  if (!chip || !event.dataTransfer || !canSet()) return;
  dragId = chip.getAttribute('data-prb-chip') ?? '';
  event.dataTransfer.effectAllowed = 'move';
  event.dataTransfer.setData('text/plain', dragId);
}

function onDragOver(event: DragEvent): void {
  const cell = near(event, '[data-prb-cell]');
  if (!cell || !dragId) return;
  event.preventDefault();
  cell.classList.add('is-over');
}

function onDragLeave(event: DragEvent): void {
  near(event, '[data-prb-cell]')?.classList.remove('is-over');
}

function onDrop(event: DragEvent): void {
  const cell = near(event, '[data-prb-cell]');
  if (!cell || !dragId) return;
  event.preventDefault();
  cell.classList.remove('is-over');
  const chip = document.querySelector(`[data-prb-chip="${dragId}"]`);
  dragId = null;
  if (chip) openPop(chip, cell.getAttribute('data-prb-cell') ?? '');
}

function onDragEnd(): void {
  dragId = null;
}

export const DRAGS = { dragstart: onDragStart, dragover: onDragOver, dragleave: onDragLeave, drop: onDrop, dragend: onDragEnd };
