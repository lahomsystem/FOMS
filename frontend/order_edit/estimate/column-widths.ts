/** 견적서 표의 칸 너비를 셈하고 남긴다. */

const TABLE_ID = 'erp-estimate-items-table';
const STORAGE_KEY = 'foms.estimatePane.columnWidths.v1';
const RESIZER_SESSION_KEY = TABLE_ID;
const DESKTOP_BREAKPOINT = 992;
const DESKTOP_POINTER_QUERY = '(hover: hover) and (pointer: fine)';

const ESTIMATE_COLUMN_SCHEMA = {
  name:   { defaultWidth: 110, minWidth: 72 },
  spec:   { defaultWidth: 168, minWidth: 80 },
  color:  { defaultWidth: 210, minWidth: 96 },
  qty:    { defaultWidth: 32,  minWidth: 28 },
  amount: { defaultWidth: 96,  minWidth: 80 }
};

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

function getColumnElements(table, colKey) {
  return {
    col: table.querySelector('colgroup col[data-col-key="' + colKey + '"]'),
    th: table.querySelector('thead th[data-col-key="' + colKey + '"]')
  };
}

function getColumnWidth(colEl, thEl) {
  const styleWidth = colEl ? parseFloat(colEl.style.width) : NaN;
  if (!isNaN(styleWidth)) return styleWidth;

  const target = thEl || colEl;
  return target ? target.getBoundingClientRect().width : NaN;
}

function setColumnWidth(table, colKey, widthPx) {
  const schema = ESTIMATE_COLUMN_SCHEMA[colKey];
  if (!schema) return;

  const nextWidth = Math.max(schema.minWidth, Math.round(widthPx));
  const columnEls = getColumnElements(table, colKey);
  if (!columnEls.col || !columnEls.th) return;

  const widthText = nextWidth + 'px';
  columnEls.col.style.width = widthText;
  columnEls.th.style.width = widthText;
  columnEls.th.style.minWidth = widthText;
  columnEls.th.style.maxWidth = widthText;
}

export function applyWidthsToCols(table, widths) {
  Object.keys(ESTIMATE_COLUMN_SCHEMA).forEach(function (key) {
    const schema = ESTIMATE_COLUMN_SCHEMA[key];
    const nextWidth = widths && widths[key] !== undefined ? widths[key] : schema.defaultWidth;
    setColumnWidth(table, key, nextWidth);
  });
}

export function collectCurrentWidths(table) {
  const result = {};
  Object.keys(ESTIMATE_COLUMN_SCHEMA).forEach(function (key) {
    const columnEls = getColumnElements(table, key);
    const width = getColumnWidth(columnEls.col, columnEls.th);
    if (!isNaN(width)) result[key] = Math.round(width);
  });
  return result;
}

export function applySchemaMinimums(table) {
  Object.keys(ESTIMATE_COLUMN_SCHEMA).forEach(function (key) {
    const schema = ESTIMATE_COLUMN_SCHEMA[key];
    const columnEls = getColumnElements(table, key);
    const currentWidth = getColumnWidth(columnEls.col, columnEls.th);
    if (!isNaN(currentWidth) && currentWidth < schema.minWidth) {
      setColumnWidth(table, key, schema.minWidth);
    }
  });
}

export function loadSavedWidths() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch (e) {
    return {};
  }
}

export function saveWidths(widths) {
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
  } catch (e) {}
}

export function normalizeTableInlineWidths(table) {
  table.style.width = '';
  table.style.minWidth = '';
}

export function getResizerConstructor() {
  if (!window.ColumnResizer) return null;
  return window.ColumnResizer.default || window.ColumnResizer;
}

export function getGripContainer(table) {
  const prev = table.previousElementSibling;
  return prev && prev.classList && prev.classList.contains('grip-container') ? prev : null;
}
