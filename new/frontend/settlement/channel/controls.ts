/** 누르고 고르고 치는 것을 잇는다. 이벤트는 모두 이 탭의 맨 바깥 요소에 달아 화면이 사라질 때 함께 없어진다. */

import { closestTo } from '../lib/dom';
import type { Board } from './board';
import type { ExportMenu } from './export-menu';
import type { View } from './query';
import type { SyncWatch } from './sync-watch';

/** 글자를 다 칠 때까지 기다리는 시간. */
const SEARCH_WAIT_MS = 350;

function searchField({ target }: Event): HTMLInputElement | null {
  return target instanceof HTMLInputElement && target.matches('[data-settlement-ch-q]') ? target : null;
}

/** 내려받기 메뉴에 닿은 누름이면 true. 바깥을 누르면 메뉴를 닫는다. */
function clickMenu(event: Event, menu: ExportMenu): boolean {
  if (!closestTo(event, '[data-settlement-ch-export]')) {
    if (menu.isOpen) menu.toggle(false);
    return false;
  }
  if (closestTo(event, '[data-settlement-ch-export-btn]')) menu.toggle(!menu.isOpen);
  else if (closestTo(event, '[data-settlement-ch-export-kind]')) menu.toggle(false);
  return true;
}

function click(event: Event, board: Board, sync: SyncWatch): void {
  const valueOf = (name: string): string | null => closestTo(event, `[${name}]`)?.getAttribute(name) ?? null;
  if (closestTo(event, '[data-settlement-ch-sync-btn]')) {
    void sync.request();
    return;
  }
  const backfill = closestTo(event, '[data-settlement-ch-backfill-btn]');
  if (backfill) {
    void sync.request(backfill.getAttribute('data-from') ?? '');
    return;
  }
  const view = valueOf('data-settlement-ch-ledger');
  if (view) {
    board.switchLedger(view as View);
    return;
  }
  const page = Number(valueOf('data-settlement-ch-page'));
  if (page >= 1 && page !== board.query.page) board.reload(page);
}

function change({ target }: Event, board: Board): void {
  if (!(target instanceof HTMLSelectElement)) return;
  const { query } = board;
  if (target.matches('[data-settlement-ch-basis]')) query.basis = target.value;
  else if (target.matches('[data-settlement-ch-granularity]')) query.granularity = target.value;
  else if (target.matches('[data-settlement-ch-type]')) query.type = target.value;
  else return;
  board.reload();
}

/** 치는 대로 묻지 않고 잠깐 기다렸다 한 번만 찾는다. Enter 를 치면 바로 찾는다. 기다리기를 그만두는 함수를 돌려준다. */
function setUpSearch(board: Board): () => void {
  let timer = 0;
  const search = (text: string): void => {
    board.query.search = text;
    board.reload();
  };
  board.root.addEventListener('input', (event) => {
    const field = searchField(event);
    if (!field) return;
    const text = field.value.trim();
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      if (text !== board.query.search) search(text);
    }, SEARCH_WAIT_MS);
  });
  board.root.addEventListener('keydown', (event) => {
    const field = event.key === 'Enter' ? searchField(event) : null;
    if (!field) return;
    event.preventDefault();
    window.clearTimeout(timer);
    search(field.value.trim());
  });
  return () => window.clearTimeout(timer);
}

export function setUpControls(board: Board, sync: SyncWatch, menu: ExportMenu): () => void {
  board.root.addEventListener('click', (event) => {
    if (!clickMenu(event, menu)) click(event, board, sync);
  });
  board.root.addEventListener('change', (event) => change(event, board));
  board.root.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !menu.isOpen) return;
    menu.toggle(false);
    menu.button?.focus();
  });
  return setUpSearch(board);
}
