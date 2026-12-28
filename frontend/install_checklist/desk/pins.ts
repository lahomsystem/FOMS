/** 도면 위의 번호. 도면을 그림으로 내보낼 때 빠지는 `.dws-ui` 층에 그린다. */
import { html, setHtml } from '../../shell/html';
import { PAPER_H, PAPER_W, place, type Spot } from '../paper';
import { board, findRow, NEW, type Wizard } from './board';
import { isChecked } from './checked';
import { isPlaced, rowsOf } from './rows';

/** 이만큼은 움직여야 끈 것으로 본다. 덜 움직였으면 누른 것이다. */
const DRAG_PX = 4;

export interface PinActions {
  /** 자리를 받는 중에 도면을 눌렀다. */
  onPlaced(spot: Spot): void;
  /** 번호를 끌어다 놓았다. */
  onMoved(): void;
  /** 번호를 눌렀다. */
  onPicked(id: string): void;
}

export function buildLayer(stage: HTMLElement): HTMLElement {
  const layer = document.createElement('div');
  layer.className = 'ck-layer dws-ui';
  stage.append(layer);
  return layer;
}

export function buildHint(canvas: HTMLElement): HTMLElement {
  const hint = document.createElement('div');
  hint.className = 'ck-hint';
  hint.hidden = true;
  hint.setAttribute('role', 'status');
  canvas.before(hint);
  return hint;
}

function drawHint(hint: HTMLElement, layer: HTMLElement): void {
  hint.hidden = board.waiting === null;
  if (hint.hidden) return;
  hint.textContent = board.waiting === NEW
    ? '확인할 자리를 도면에서 누르세요 · Esc 취소' : '이 내용의 자리를 도면에서 누르세요 · Esc 취소';
  const canvas = layer.closest('.dws-canvas')?.getBoundingClientRect();
  if (!canvas) return;
  hint.style.left = `${canvas.left + canvas.width / 2}px`;
  hint.style.top = `${canvas.top + 14}px`;
}

export function drawPins(layer: HTMLElement, hint: HTMLElement, wizard: Wizard): void {
  const sheet = wizard.sheet();
  const placed = sheet ? rowsOf(sheet).map((row, index) => ({ row, number: index + 1 })).filter(({ row }) => isPlaced(row)) : [];
  setHtml(layer, html`${placed.map(({ row, number }) => html`
    <button type="button" class="ck-pin${sheet && isChecked(sheet.id, row) ? ' done' : ''}${row.id === board.selected ? ' on' : ''}"
      data-ck-pin="${row.id}" aria-label="${number}번 ${row.text}"><span><b>${number}</b></span></button>`)}`);
  placed.forEach(({ row }, index) => {
    const pin = layer.children[index];
    if (pin instanceof HTMLElement && isPlaced(row)) place(pin, row);
  });
  layer.classList.toggle('is-place', board.waiting !== null);
  drawHint(hint, layer);
}

function spotOf(layer: HTMLElement, event: PointerEvent): Spot {
  const box = layer.getBoundingClientRect();
  const inside = (value: number, most: number): number => Math.round(Math.min(most, Math.max(0, value * most)));
  return { x: inside((event.clientX - box.left) / box.width, PAPER_W), y: inside((event.clientY - box.top) / box.height, PAPER_H) };
}

function dragPin(layer: HTMLElement, pin: HTMLElement, down: PointerEvent, wizard: Wizard, actions: PinActions): void {
  const row = findRow(wizard, pin.dataset.ckPin);
  if (!row) return;
  let hasMoved = false;
  const move = (event: PointerEvent): void => {
    hasMoved ||= wizard.canSave() && Math.hypot(event.clientX - down.clientX, event.clientY - down.clientY) > DRAG_PX;
    if (!hasMoved) return;
    const spot = spotOf(layer, event);
    Object.assign(row, spot);
    place(pin, spot);
  };
  const stop = (): void => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', stop);
    window.removeEventListener('pointercancel', stop);
    if (hasMoved) actions.onMoved();
    else actions.onPicked(row.id);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', stop);
  window.addEventListener('pointercancel', stop);
}

export function listenToLayer(layer: HTMLElement, wizard: Wizard, actions: PinActions): void {
  layer.addEventListener('pointerdown', (event) => {
    const pin = (event.target as Element).closest<HTMLElement>('[data-ck-pin]');
    if (event.button !== 0 || (!pin && board.waiting === null)) return;
    // 아래 도면이 이 누름으로 그림을 고르거나 화면을 끌지 않게 한다.
    event.preventDefault();
    event.stopPropagation();
    if (board.waiting !== null) actions.onPlaced(spotOf(layer, event));
    else if (pin) dragPin(layer, pin, event, wizard, actions);
  });
}
