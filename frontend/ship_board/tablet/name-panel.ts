/** 열린 이름판 하나를 붙들고, 글을 적고 자리를 잡고 닫는다. */
import { close as closeItems } from '../item-workers/panel';
import { place } from '../item-workers/place';
import { reloadScreen } from '../lib/reload-screen';

interface Board {
  opened: {
    panel: HTMLElement;
    /** 판을 연 시공자 단추. */
    cell: HTMLElement;
  } | null;
  /** 저장하고 있다. */
  busy: boolean;
  /** 저장한 것이 있어, 닫으면 화면을 다시 받는다. */
  changed: boolean;
}

export const board: Board = { opened: null, busy: false, changed: false };

/** 판 아래에 안내를 적는다. */
export function say(text: string): void {
  const line = board.opened?.panel.querySelector('.foms-ship-names__msg');
  if (line) line.textContent = text;
}

export function setBusy(on: boolean): void {
  board.busy = on;
  board.opened?.panel.classList.toggle('is-busy', on);
}

export function placeBoard(): void {
  if (board.opened) place(board.opened.panel, board.opened.cell);
}

/** 묶음과 색은 서버가 정하므로 그날 화면을 다시 받는다. 휴대폰은 세부 창에 알리면 그쪽이 다시 받는다. */
function refreshDay(): void {
  if (document.querySelector('[data-ship-ph].is-drawer')) document.dispatchEvent(new CustomEvent('foms:ship-phone-edit-saved'));
  else reloadScreen();
}

export function closeBoard(): void {
  const { opened, changed } = board;
  if (!opened) return;
  opened.panel.remove();
  opened.cell.classList.remove('is-open');
  closeItems(changed);
  Object.assign(board, { opened: null, busy: false, changed: false });
  if (changed) refreshDay();
}

/** 이미 새 화면이 왔을 때 판만 치운다. */
export function dropBoard(): void {
  if (!board.opened) return;
  board.changed = false;
  closeBoard();
}
