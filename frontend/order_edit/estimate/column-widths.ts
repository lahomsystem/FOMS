/** 견적서 표의 칸 너비를 셈하고 남긴다. */

const TABLE_ID = 'erp-estimate-items-table';
const STORAGE_KEY = 'foms.estimatePane.columnWidths.v1';
const RESIZER_SESSION_KEY = TABLE_ID;
const DESKTOP_BREAKPOINT = 992;
const DESKTOP_POINTER_QUERY = '(hover: hover) and (pointer: fine)';

type ColumnKey = 'name' | 'spec' | 'color' | 'qty' | 'amount';

/** 칸마다 정한 너비(px). 브라우저에 남긴 것을 읽을 때는 빠진 칸이 있을 수 있다. */
export type ColumnWidths = { [key in ColumnKey]?: number };

export interface ResizerOptions {
  resizeMode: 'fit';
  liveDrag: boolean;
  minWidth: number;
  headerOnly: boolean;
  removePadding: boolean;
  serialize: boolean;
  draggingClass: string;
  gripInnerHtml: string;
  onResize: () => void;
}

/** 공용 스크립트(column-resizer.js)가 표에 달아 준 손잡이. */
export interface Resizer {
  destroy?: () => void;
  onResize?: () => void;
}

type ResizerConstructor = new (table: HTMLElement, options: ResizerOptions) => Resizer;

/** 공용 스크립트는 싣는 방법에 따라 생성자를 바로 올리기도 하고 `default` 에 담아 올리기도 한다. */
type WithResizer = Window & { ColumnResizer?: ResizerConstructor & { default?: ResizerConstructor } };

const ESTIMATE_COLUMN_SCHEMA: Record<ColumnKey, { defaultWidth: number; minWidth: number }> = {
  name:   { defaultWidth: 110, minWidth: 72 },
  spec:   { defaultWidth: 168, minWidth: 80 },
  color:  { defaultWidth: 210, minWidth: 96 },
  qty:    { defaultWidth: 32,  minWidth: 28 },
  amount: { defaultWidth: 96,  minWidth: 80 }
};

const COLUMN_KEYS = Object.keys(ESTIMATE_COLUMN_SCHEMA) as ColumnKey[];

export function getTable() {
  return document.getElementById(TABLE_ID);
}

export function isEstimateDocumentVisible() {
  const viewport = document.getElementById('est-viewport');
  return !!(viewport && !viewport.classList.contains('erp-est-hidden'));
}

export function canUseDesktopResize() {
  if (window.innerWidth <= DESKTOP_BREAKPOINT) return false;
  if (typeof window.matchMedia !== 'function') return true;
  return window.matchMedia(DESKTOP_POINTER_QUERY).matches;
}

function getColumnElements(table: HTMLElement, colKey: ColumnKey) {
  return {
    col: table.querySelector<HTMLElement>('colgroup col[data-col-key="' + colKey + '"]'),
    th: table.querySelector<HTMLElement>('thead th[data-col-key="' + colKey + '"]')
  };
}

function getColumnWidth(colEl: HTMLElement | null, thEl: HTMLElement | null) {
  const styleWidth = colEl ? parseFloat(colEl.style.width) : NaN;
  if (!isNaN(styleWidth)) return styleWidth;

  const target = thEl || colEl;
  return target ? target.getBoundingClientRect().width : NaN;
}

function setColumnWidth(table: HTMLElement, colKey: ColumnKey, widthPx: number) {
  const schema = ESTIMATE_COLUMN_SCHEMA[colKey];
  const nextWidth = Math.max(schema.minWidth, Math.round(widthPx));
  const columnEls = getColumnElements(table, colKey);
  if (!columnEls.col || !columnEls.th) return;

  const widthText = nextWidth + 'px';
  columnEls.col.style.width = widthText;
  columnEls.th.style.width = widthText;
  columnEls.th.style.minWidth = widthText;
  columnEls.th.style.maxWidth = widthText;
}

export function applyWidthsToCols(table: HTMLElement, widths: ColumnWidths) {
  COLUMN_KEYS.forEach(function (key) {
    const schema = ESTIMATE_COLUMN_SCHEMA[key];
    const nextWidth = widths[key] !== undefined ? widths[key] : schema.defaultWidth;
    setColumnWidth(table, key, nextWidth);
  });
}

export function collectCurrentWidths(table: HTMLElement): ColumnWidths {
  const result: ColumnWidths = {};
  COLUMN_KEYS.forEach(function (key) {
    const columnEls = getColumnElements(table, key);
    const width = getColumnWidth(columnEls.col, columnEls.th);
    if (!isNaN(width)) result[key] = Math.round(width);
  });
  return result;
}

export function applySchemaMinimums(table: HTMLElement) {
  COLUMN_KEYS.forEach(function (key) {
    const schema = ESTIMATE_COLUMN_SCHEMA[key];
    const columnEls = getColumnElements(table, key);
    const currentWidth = getColumnWidth(columnEls.col, columnEls.th);
    if (!isNaN(currentWidth) && currentWidth < schema.minWidth) {
      setColumnWidth(table, key, schema.minWidth);
    }
  });
}

export function loadSavedWidths(): ColumnWidths {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    // 남긴 글이 깨졌으면 처음 너비로 그린다.
    return {};
  }
}

export function saveWidths(widths: ColumnWidths) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(widths));
  } catch (e) {
    console.error('[estimate-table-columns] 컬럼 폭 저장 실패', e);
  }
}

export function clearSavedWidths() {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch (e) {
    console.error('[estimate-table-columns] 컬럼 폭 초기화 실패', e);
  }
}

export function clearLibrarySessionStore() {
  try {
    sessionStorage.removeItem(RESIZER_SESSION_KEY);
  } catch {
    // 저장소를 막아 둔 브라우저에는 지울 것도 없다.
  }
}

export function normalizeTableInlineWidths(table: HTMLElement) {
  table.style.width = '';
  table.style.minWidth = '';
}

export function getResizerConstructor() {
  const loaded = (window as WithResizer).ColumnResizer;
  if (!loaded) return null;
  return loaded.default || loaded;
}

export function getGripContainer(table: HTMLElement) {
  const prev = table.previousElementSibling;
  return prev && prev.classList.contains('grip-container') ? prev : null;
}
