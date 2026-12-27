/** 목록 표의 칸 너비를 끌어서 바꾼다. */
import { showErpToast } from './core';

interface Grid {
  table: Element;
  storageKey: string;
}

export interface GridConfig {
  tableSelector: Element | string;
  resetButtonSelector?: string;
  storageKey?: string;
}

const NARROWEST = 50;

const headCells = (grid: Grid): NodeListOf<HTMLElement> => grid.table.querySelectorAll<HTMLElement>('thead th');

/** 빈 글을 주면 화면 모양 파일에 정한 너비로 돌아간다. */
function setWidth(cell: HTMLElement | undefined, width: string): void {
  if (!cell) return;
  cell.style.width = width;
  cell.style.minWidth = width;
  cell.style.maxWidth = width;
}

function saveWidths(grid: Grid): void {
  const widths: Record<string, string> = {};
  headCells(grid).forEach((cell, index) => {
    if (cell.style.width) widths[index] = cell.style.width;
  });
  try {
    localStorage.setItem(grid.storageKey, JSON.stringify(widths));
  } catch (e) {
    console.error('컬럼 폭 저장 실패', e);
  }
}

function restoreWidths(grid: Grid): void {
  try {
    const saved = localStorage.getItem(grid.storageKey);
    if (!saved) return;
    const widths: Record<string, string> = JSON.parse(saved);
    const cells = headCells(grid);
    Object.entries(widths).forEach(([index, width]) => setWidth(cells[Number(index)], width));
  } catch (e) {
    console.error('컬럼 폭 복원 실패', e);
  }
}

function resetWidths(grid: Grid): void {
  localStorage.removeItem(grid.storageKey);
  headCells(grid).forEach((cell) => setWidth(cell, ''));
  showErpToast('컬럼 폭이 초기화되었습니다.', 'success');
}

/** 마지막 칸을 뺀 모든 칸의 끝에 손잡이를 단다. 이미 달린 칸은 그대로 둔다. */
function addHandles(grid: Grid, onGrab: (e: MouseEvent, cell: HTMLElement, index: number) => void): void {
  const cells = headCells(grid);
  cells.forEach((cell, index) => {
    if (index === cells.length - 1 || cell.querySelector('.erp-col-resizer')) return;
    const handle = document.createElement('div');
    handle.className = 'erp-col-resizer';
    handle.addEventListener('mousedown', (e) => onGrab(e, cell, index));
    // 손잡이를 눌렀을 때 그 칸의 정렬까지 눌리지 않게 한다.
    handle.addEventListener('click', (e) => e.stopPropagation());
    cell.appendChild(handle);
  });
}

/** 하나만 만들어 두고, 화면을 갈아 끼울 때마다 `init` 으로 새 표를 넘긴다. */
export function makeGridResize(): { init(config: GridConfig): void } {
  let grid: Grid | null = null;
  const drag = { column: -1, startX: 0, startWidth: 0 };

  const onGrab = (e: MouseEvent, cell: HTMLElement, index: number): void => {
    e.preventDefault();
    Object.assign(drag, { column: index, startX: e.pageX, startWidth: cell.offsetWidth });
    document.body.style.cursor = 'col-resize';
    grid?.table.classList.add('resizing');
  };
  const onMouseMove = (e: MouseEvent): void => {
    if (!grid || drag.column < 0) return;
    const width = Math.max(NARROWEST, drag.startWidth + e.pageX - drag.startX);
    setWidth(headCells(grid)[drag.column], width + 'px');
  };
  const onMouseUp = (): void => {
    if (!grid || drag.column < 0) return;
    saveWidths(grid);
    drag.column = -1;
    document.body.style.cursor = '';
    grid.table.classList.remove('resizing');
  };
  const onReset = (): void => {
    if (grid) resetWidths(grid);
  };

  function init(config: GridConfig): void {
    const { tableSelector, resetButtonSelector } = config;
    const table = tableSelector instanceof Element ? tableSelector : document.querySelector(tableSelector);
    if (!table) return;
    grid = { table, storageKey: config.storageKey || 'erp-grid-widths' };
    restoreWidths(grid);
    addHandles(grid, onGrab);
    // 같은 함수를 다시 걸어도 한 번만 걸린다.
    document.addEventListener('mousemove', onMouseMove); // perf-ok: 대시보드 묶음은 entry.ts 가 문서마다 한 번만 싣는다. 다시 불려도 같은 함수다
    document.addEventListener('mouseup', onMouseUp); // perf-ok: 대시보드 묶음은 entry.ts 가 문서마다 한 번만 싣는다. 다시 불려도 같은 함수다
    if (resetButtonSelector) document.querySelector(resetButtonSelector)?.addEventListener('click', onReset);
  }

  return { init };
}
