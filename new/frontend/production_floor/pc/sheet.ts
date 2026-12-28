/** PC 에서 공정 칸을 누르면 그 주문 · 그 공정의 도면 목록을 창으로 연다. 첫 화면과 작업 시트가 함께 쓴다. */

import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { pcSheetWrite } from '../lib/sheet-links';
import { press } from './sheet-act';
import { load } from './sheet-load';
import { ACT, box, closeButton, piece, root, say, setNote, state } from './sheet-page';

const CELL = 'data-foms-pc-sheet';
const ROW = 'data-foms-home-dayrow';

const LABELS: Record<string, string> = { cut: '재단', edge: '엣지', assemble: '조립', inspect: '검수' };

/** 앞서 연 칸의 내용을 비운다. */
function clear(): void {
  setNote('note');
  setNote('start');
  pcSheetWrite()?.hideAsk(box);
  piece('tools').textContent = '';
  piece('rows').textContent = '';
  piece('log').hidden = true;
  piece('loghead').hidden = true;
}

function open(cell: HTMLElement): void {
  const row = cell.closest(`[${ROW}]`) ?? root;
  window.clearTimeout(state.busyTimer);
  Object.assign(state, {
    id: attr(row, ROW) || attr(root, 'data-order-id'), part: attr(cell, CELL), opener: cell, sheet: null,
    turn: state.turn + 1, busy: false, dirty: false, reload: false, drawn: new Map(),
  });
  piece('title').textContent = LABELS[state.part] ?? state.part;
  piece('sub').textContent = `${row.querySelector('.fpc-nm b')?.textContent ?? ''} #${state.id}`;
  clear();
  say('불러오는 중…');
  box.hidden = false;
  box.setAttribute('aria-hidden', 'false');
  piece('body').scrollTop = 0;
  closeButton().focus();
  void load(false);
}

/** 누른 칸. 저장하면서 칸을 바꿔 끼웠으면 그 자리의 새 칸이다. */
function openedCell(): HTMLElement | null {
  if (state.opener?.isConnected) return state.opener;
  const row = root.hasAttribute('data-foms-prod-home') ? `[${ROW}="${state.id}"] ` : '';
  return root.querySelector<HTMLElement>(`${row}[${CELL}="${state.part}"]`);
}

/** 저장하는 중에는 닫지 않는다. 끝나야 뒤에 있는 줄을 고치고 제작 완료를 물을 수 있다. */
function close(): void {
  if (box.hidden || state.busy) return;
  state.turn += 1;
  box.hidden = true;
  box.setAttribute('aria-hidden', 'true');
  piece('tools').textContent = '';
  if (state.dirty) pcSheetWrite()?.afterClose(root, state.reload);
  openedCell()?.focus();
}

/** 작업 시트가 공정 칸을 누른 것으로 알지 않게, 칸과 창 안의 누르기는 먼저 받아 밖으로 보내지 않는다. */
function onClick(event: Event): void {
  const target = event.target as Element;
  const cell = target.closest<HTMLElement>(`[${CELL}]`);
  if (cell && !box.contains(cell)) {
    event.preventDefault();
    event.stopPropagation();
    open(cell);
    return;
  }
  if (!box.contains(target)) return;
  event.stopPropagation();
  const pressed = target.closest<HTMLElement>(`[${ACT}]`);
  if (pressed) press(pressed);
  else if (target.closest('[data-foms-pc-sheet-close]')) close();
}

function onCellKey(event: KeyboardEvent): void {
  const cell = (event.target as Element).closest<HTMLElement>(`[${CELL}]`);
  if (!cell || (event.key !== 'Enter' && event.key !== ' ')) return;
  event.preventDefault();
  open(cell);
}

/** 초점이 창 안에서만 돌게 한다. */
function moveFocus(back: boolean): boolean {
  const stops = Array.from(box.querySelectorAll<HTMLButtonElement>('a[href], button')).filter((node) => node.offsetParent !== null && !node.disabled);
  const now = stops.findIndex((node) => node === document.activeElement);
  const next = back && now < 0 ? stops.length - 1 : (now + (back ? -1 : 1) + stops.length) % stops.length;
  stops[next]?.focus();
  return stops.length > 0;
}

/** 확인 창이 위에 떠 있으면 자판은 그 창이 듣는다. */
function onKey(event: KeyboardEvent): void {
  const confirm = document.querySelector<HTMLElement>('[data-foms-sheet-confirm]');
  if (box.hidden || !box.isConnected || confirm?.hidden === false) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    close();
  } else if (event.key === 'Tab' && moveFocus(event.shiftKey)) event.preventDefault();
}

/** '남은 공정'에서 온 화면은 테두리 친 줄의 그 공정을 바로 연다. 뒤로 가거나 새로 읽었을 때 또 열지 않게 기록에 남긴다. */
function openAsked(): void {
  const part = attr(box, 'data-foms-pc-sheet-open');
  const { history } = window;
  if (!part || (history.state as { fomsPcOpen?: number } | null)?.fomsPcOpen) return;
  const cell = root.querySelector<HTMLElement>(`[${ROW}].is-focus`)?.querySelector<HTMLElement>(`[${CELL}="${part}"]`);
  if (!cell) return;
  try {
    history.replaceState({ ...history.state, fomsPcOpen: 1 }, '');
  } catch {
    // 기록에 남기지 못해도 창은 연다.
  }
  open(cell);
}

export function startPcSheet(): void {
  if (!box) return;
  root.addEventListener('click', onClick, true);
  root.addEventListener('keydown', onCellKey);
  document.addEventListener('keydown', onKey, true);
  stopWhenRemoved(root, [() => document.removeEventListener('keydown', onKey, true)]);
  openAsked();
}
