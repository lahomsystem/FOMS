/**
 * PC 표의 열 너비를 끌어서 조절하고 기억한다.
 * 기본 너비는 CSS(`#as-dashboard-table col[data-col-key]`)가 갖고, 여기서는 손으로 바꾼 너비만 덮는다.
 * 그래서 처음 너비로 되돌릴 때는 덮은 것을 지우기만 하면 된다.
 */
import { oldScriptRan } from '../shell/hub';
import { closestOf, listen } from './listen';

/** 옛 스크립트가 문서에 이벤트를 달았다는 표시. */
const OLD_MARK = '__FOMS_AS_COLUMNS_BOUND';
const TABLE_ID = 'as-dashboard-table';
const STORAGE_KEY = 'foms.asDashboard.columnWidths.v1';
const RESET_BTN_ID = 'as-btn-reset-column-widths';
/** PC 표가 보이기 시작하는 창 너비. */
const DESKTOP_MIN_WIDTH = 768;

/**
 * 열마다 끌어서 줄일 수 있는 가장 좁은 너비(px). 그 열의 내용이 읽히는 최소 너비다.
 * address · content 는 더 낮추면 글이 한 글자씩 세로로 흐른다.
 */
const MIN_WIDTHS: Record<string, number> = {
  order: 56,
  received: 88,
  visit: 150,
  completed: 150,
  manager: 64,
  workers: 80,
  customer: 96,
  address: 180,
  attach: 48,
  blueprint: 44,
  content: 200,
  status: 76,
};

type Widths = Record<string, number>;

/** 저장해 둔 너비. 값이 깨졌거나 저장소가 막혔으면 빈 것이다. */
function loadSavedWidths(): Widths {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? (parsed as Widths) : {};
  } catch {
    return {};
  }
}

function saveWidths(widths: Widths): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(widths));
  } catch {
    // 저장소를 막아 둔 브라우저에서는 기억만 하지 않는다.
  }
}

function isDesktop(): boolean {
  return window.matchMedia(`(min-width: ${DESKTOP_MIN_WIDTH}px)`).matches;
}

function getCols(table: Element): NodeListOf<HTMLElement> {
  return table.querySelectorAll<HTMLElement>('colgroup col[data-col-key]');
}

function applySavedWidths(table: Element, saved: Widths): void {
  getCols(table).forEach((col) => {
    const width = saved[col.dataset.colKey ?? ''];
    if (typeof width === 'number' && width > 0) col.style.width = width + 'px';
  });
}

/** 지금 그려진 너비 전부. 한 열을 옮기면 옆 열의 너비도 바뀌므로 통째로 저장한다. */
function collectWidths(table: Element): Widths {
  const widths: Widths = {};
  getCols(table).forEach((col) => {
    const width = Math.round(col.getBoundingClientRect().width);
    if (width > 0) widths[col.dataset.colKey ?? ''] = width;
  });
  return widths;
}

/** 손잡이를 끄는 동안 너비를 바꾸고, 놓으면 저장한다. 손잡이가 포인터를 붙들어 표 밖으로 나가도 끊기지 않는다. */
function drag(e: PointerEvent, table: HTMLElement, col: HTMLElement, min: number): void {
  const handle = e.currentTarget as HTMLElement;
  const startX = e.clientX;
  const startWidth = col.getBoundingClientRect().width;

  table.classList.add('col-resizing');
  document.body.classList.add('col-resizing-active');
  try {
    handle.setPointerCapture(e.pointerId);
  } catch {
    // 붙들지 못해도 손잡이 위에서는 끌린다.
  }

  const onMove = (ev: PointerEvent): void => {
    col.style.width = Math.max(min, startWidth + (ev.clientX - startX)) + 'px';
  };
  const onUp = (): void => {
    handle.removeEventListener('pointermove', onMove);
    handle.removeEventListener('pointerup', onUp);
    handle.removeEventListener('pointercancel', onUp);
    table.classList.remove('col-resizing');
    document.body.classList.remove('col-resizing-active');
    saveWidths(collectWidths(table));
  };

  handle.addEventListener('pointermove', onMove);
  handle.addEventListener('pointerup', onUp);
  handle.addEventListener('pointercancel', onUp);
}

function onHandlePointerDown(e: PointerEvent, table: HTMLElement): void {
  if (!isDesktop() || e.button !== 0) return;
  const th = (e.currentTarget as Element).closest<HTMLElement>('th[data-col-key]');
  if (!th) return;
  const key = th.dataset.colKey ?? '';
  const col = table.querySelector<HTMLElement>(`colgroup col[data-col-key="${key}"]`);
  if (!col) return;
  e.preventDefault();
  e.stopPropagation();
  drag(e, table, col, MIN_WIDTHS[key] || 48);
}

/** 표 하나에 한 번만 단다. 표를 새로 받으면 새 표라 다시 단다. 표시는 옛 스크립트와 같이 쓴다. */
function bindHandles(table: HTMLElement): void {
  if (table.dataset.asResizeBound === '1') return;
  table.dataset.asResizeBound = '1';
  table.querySelectorAll<HTMLElement>('thead th[data-col-key] .col-resize-handle').forEach((handle) => {
    handle.addEventListener('pointerdown', (e) => onHandlePointerDown(e, table));
  });
}

function fitColumns(): void {
  const table = document.getElementById(TABLE_ID);
  if (!table || !isDesktop()) return;
  applySavedWidths(table, loadSavedWidths());
  bindHandles(table);
}

/** 처음 너비로 되돌린다. */
function onReset(e: Event): void {
  if (!closestOf(e, '#' + RESET_BTN_ID)) return;
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // 저장소를 막아 두었으면 지울 것도 없다.
  }
  const table = document.getElementById(TABLE_ID);
  if (table) getCols(table).forEach((col) => { col.style.width = ''; });
}

/** 지금 표를 맞추고, 화면 조각이 바뀌거나 PC 표를 늦게 받으면 다시 맞춘다. 옛 스크립트가 켜져 있으면 그쪽에 맡긴다. */
export function listenColumns(): void {
  const unlessOld = (act: (e: Event) => void) => (e: Event): void => { if (!oldScriptRan(OLD_MARK)) act(e); };
  fitColumns();
  listen(document, 'foms:erp-shell-fragment-swapped' as keyof DocumentEventMap, unlessOld(fitColumns));
  listen(document, 'foms:as-pc-table-loaded' as keyof DocumentEventMap, unlessOld(fitColumns));
  listen(document, 'click', unlessOld(onReset));
}
