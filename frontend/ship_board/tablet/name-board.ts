/** 시공자 칸을 누르면 그 옆에 이름판을 띄운다. 이름을 누르면 바로 저장한다. */
import type { Html } from '../../shell/html';
import { NOTHING, html, setHtml } from '../../shell/html';
import { stopWhenRemoved } from '../../shell/screen';
import { expand } from '../item-workers/fold';
import { holder, isItemCell } from '../item-workers/items';
import type { NameBoard } from '../item-workers/panel';
import { check, open as openItems, pick } from '../item-workers/panel';
import { MAX, join, ourNamesFirst } from '../item-workers/rules';
import type { Presses } from '../lib/listen';
import { pressFirst } from '../lib/listen';
import { drawNames } from './name-buttons';
import { board, closeBoard, dropBoard, placeBoard, say } from './name-panel';
import { cellNames, ensurePerson, everyone, readPeople } from './name-people';
import { post, save } from './name-save';

const INPUT = 'foms-ship-names__input';

/** 마우스를 쓰는 넓은 화면에서는 직접 쓰는 칸을 처음부터 열어 둔다. */
const PC = '(min-width: 992px) and (pointer: fine)';

function redraw(): void {
  if (board.opened) drawNames(board.opened.panel, board.opened.cell);
}

/** 품목 체크 목록이 이름판에 부탁하는 일. */
const forItems: NameBoard = { post, msg: say, grid: redraw, person: ensurePerson, people: everyone };

/** 이름을 넣거나, 이미 든 이름이면 뺀다. 우리 시공자를 앞에 두고 저장한다. */
function toggle(cell: HTMLElement, name: string): void {
  if (isItemCell(cell)) {
    pick(name);
    return;
  }
  const names = cellNames(cell);
  const isOn = names.includes(name);
  if (!isOn && names.length >= MAX) {
    say(`한 줄에 ${MAX}명까지 넣을 수 있어요`);
    return;
  }
  const at = names.indexOf(name);
  const next = isOn ? names.filter((_, i) => i !== at) : join(names, name, everyone(), cell);
  void save(cell, ourNamesFirst(next, everyone()));
}

/** 잔금을 받았는지 알린다. 받지 않았어도 시공자는 고를 수 있다. */
function balanceLine(cell: Element): Html {
  const paid = cell.closest('[data-ship-pay]')?.getAttribute('data-ship-pay');
  if (paid === undefined) return NOTHING;
  return paid === '1'
    ? html`<p class="ship-pop-pay is-paid">잔금 완료</p>`
    : html`<p class="ship-pop-pay is-not">아직 잔금 확인이 안 된 주문입니다</p>`;
}

function panelHtml(cell: Element): Html {
  const around = holder(cell);
  const title = around ? around.getAttribute('data-iw-label') : cell.getAttribute('data-label');
  return html`<div class="foms-ship-names__top"><div class="foms-ship-names__head">
    <div class="foms-ship-names__title">${title}</div>
    <p class="foms-ship-names__hint">누르면 바로 저장돼요 · 한 명 더 누르면 함께 가요</p></div>
    <button type="button" class="foms-ship-names__close" data-ship-act="close" aria-label="닫기">✕</button></div>${balanceLine(cell)}
    <div class="foms-ship-names__grid"></div>
    <div class="foms-ship-names__write" hidden><input type="text" class="${INPUT}" maxlength="40" placeholder="이름이나 지역" aria-label="직접 쓰기">
    <button type="button" class="foms-ship-names__btn" data-ship-act="add">넣기</button></div>
    <div class="foms-ship-names__foot"><button type="button" class="foms-ship-names__btn" data-ship-act="write">직접 쓰기</button>
    <button type="button" class="foms-ship-names__btn" data-ship-act="clear">비우기</button></div>
    <div class="foms-ship-names__msg" role="status" aria-live="polite"></div>`;
}

/** 휴대폰 세부 창에서 열면 화면 아래에서 올라온다. */
function buildPanel(cell: Element): HTMLElement {
  const panel = document.createElement('div');
  panel.className = `foms-ship-names${cell.closest('[data-ship-ph]') ? ' is-sheet' : ''}`;
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-label', '시공자 고르기');
  setHtml(panel, panelHtml(cell));
  if (window.matchMedia?.(PC).matches) panel.querySelector<HTMLElement>('.foms-ship-names__write')!.hidden = false;
  return panel;
}

/** 태블릿에서 접힌 줄이면 먼저 펼치고 첫 품목의 판을 연다. */
function open(pressed: HTMLElement): void {
  const around = pressed.closest('[data-ship-people]');
  if (around?.getAttribute('data-ship-can-assign') !== 'true') return;
  readPeople(around);
  const cell = expand(pressed, ensurePerson);
  const panel = buildPanel(cell);
  board.opened = { panel, cell };
  board.changed = false;
  document.body.append(panel);
  cell.classList.add('is-open');
  openItems(panel, cell, forItems);
  redraw();
  placeBoard();
}

function clear(cell: HTMLElement): void {
  if (isItemCell(cell)) pick(null);
  else void save(cell, []);
}

function showInput(panel: HTMLElement): void {
  const row = panel.querySelector<HTMLElement>('.foms-ship-names__write');
  if (row) row.hidden = false;
  row?.querySelector('input')?.focus();
}

/** 직접 쓴 이름을 넣는다. 이미 든 이름이면 그대로 둔다. */
function addWritten(panel: HTMLElement, cell: HTMLElement): void {
  const input = panel.querySelector<HTMLInputElement>(`.${INPUT}`);
  const name = input?.value.trim() ?? '';
  if (input) input.value = '';
  if (name && !cellNames(cell).includes(name)) toggle(cell, name);
}

function pressPanel(target: Element, { panel, cell }: NonNullable<typeof board.opened>): void {
  const presses: Presses = {
    '[data-ship-name]': (button) => { if (!button.disabled) toggle(cell, button.getAttribute('data-ship-name') ?? ''); },
    '[data-iw-chk]': (button) => check(Number(button.getAttribute('data-iw-chk'))),
    '[data-ship-act="close"]': closeBoard,
    '[data-ship-act="clear"]': () => clear(cell),
    '[data-ship-act="write"]': () => showInput(panel),
    '[data-ship-act="add"]': () => addWritten(panel, cell),
  };
  pressFirst(target, presses);
}

/** 판이 열려 있을 때 바깥을 누르면 판만 닫는다. 뒤에 있는 줄의 세부 창이 열리지 않게 누름을 여기서 멈춘다. */
function onClick(event: MouseEvent): void {
  const { target } = event;
  if (!(target instanceof Element)) return;
  const { opened, changed } = board;
  if (opened?.panel.contains(target)) {
    pressPanel(target, opened);
    return;
  }
  const pressed = target.closest<HTMLElement>('[data-ship-worker-cell]');
  if (!opened && !pressed) return;
  event.preventDefault();
  event.stopPropagation();
  closeBoard();
  if (pressed && pressed !== opened?.cell && !(opened && changed)) open(pressed);
}

function onKey(event: KeyboardEvent): void {
  const { opened } = board;
  if (!opened) return;
  if (event.key === 'Escape') {
    event.stopPropagation();
    closeBoard();
  } else if (event.key === 'Enter' && event.target instanceof Element && event.target.classList.contains(INPUT)) {
    event.preventDefault();
    addWritten(opened.panel, opened.cell);
  }
}

/** 판 안의 목록을 굴릴 때는 판을 옮기지 않는다. */
function onScroll({ target }: Event): void {
  if (!(target instanceof Element && board.opened?.panel.contains(target))) placeBoard();
}

/** 화면이 바뀌어 누른 칸이 사라졌으면 판을 치운다. */
function onSwapped(): void {
  if (board.opened && !board.opened.cell.isConnected) dropBoard();
}

const SWAPPED = 'foms:erp-shell-fragment-swapped';

/** 누름과 키는 다른 스크립트보다 먼저 받아야 해서 잡는 차례(capture)에 듣는다. */
export function startNameBoard(root: HTMLElement): void {
  document.addEventListener('click', onClick, true);
  document.addEventListener('keydown', onKey, true);
  window.addEventListener('scroll', onScroll, true);
  window.addEventListener('resize', placeBoard);
  document.addEventListener(SWAPPED, onSwapped);
  stopWhenRemoved(root, [
    dropBoard,
    () => document.removeEventListener('click', onClick, true),
    () => document.removeEventListener('keydown', onKey, true),
    () => window.removeEventListener('scroll', onScroll, true),
    () => window.removeEventListener('resize', placeBoard),
    () => document.removeEventListener(SWAPPED, onSwapped),
  ]);
}
