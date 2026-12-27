/** 견적서 표의 칸 너비를 끌어서 바꾼다. */
import { offer } from '../../shell/hub';
import {
  type Resizer,
  applySchemaMinimums,
  applyWidthsToCols,
  canUseDesktopResize,
  clearLibrarySessionStore,
  clearSavedWidths,
  collectCurrentWidths,
  getGripContainer,
  getResizerConstructor,
  getTable,
  isEstimateDocumentVisible,
  loadSavedWidths,
  normalizeTableInlineWidths,
  saveWidths,
} from './column-widths';

let viewportTimer = 0;
let lastViewportMode: 'desktop' | 'static' | null = null;
let desktopResizer: Resizer | null = null;
let desktopResizeListener: (() => void) | null = null;
let isDesktopResizeListenerAttached = false;
let resetBound = false;
let watchingWindow = false;

function destroyDesktopResizer(table: HTMLElement) {
  if (desktopResizer && typeof desktopResizer.destroy === 'function') {
    desktopResizer.destroy();
  }
  desktopResizer = null;
  desktopResizeListener = null;
  isDesktopResizeListenerAttached = false;

  if (table) {
    const gripContainer = getGripContainer(table);
    if (gripContainer && gripContainer.parentNode) {
      gripContainer.parentNode.removeChild(gripContainer);
    }
  }
}

function syncDesktopGripPositions() {
  if (!desktopResizer || typeof desktopResizer.onResize !== 'function') return;
  desktopResizer.onResize();
}

function attachDesktopResizeListener() {
  if (!desktopResizeListener || isDesktopResizeListenerAttached) return;
  window.addEventListener('resize', desktopResizeListener);
  isDesktopResizeListenerAttached = true;
}

function detachDesktopResizeListener() {
  if (!desktopResizeListener || !isDesktopResizeListenerAttached) return;
  window.removeEventListener('resize', desktopResizeListener);
  isDesktopResizeListenerAttached = false;
}

function initDesktopResizer(table: HTMLElement) {
  if (desktopResizer) return;

  const ResizerCtor = getResizerConstructor();
  if (!ResizerCtor) {
    console.warn('[estimate-table-columns] ColumnResizer unavailable — fallback static widths only');
    return;
  }

  if (table.clientWidth <= 0) return;

  clearLibrarySessionStore();
  desktopResizer = new ResizerCtor(table, {
    resizeMode: 'fit',
    liveDrag: true,
    minWidth: 28,
    headerOnly: true,
    removePadding: false,
    serialize: false,
    draggingClass: 'erp-est-col-resizer-active',
    gripInnerHtml: '<div class="erp-est-col-resizer-grip"></div>',
    onResize: function () {
      applySchemaMinimums(table);
      saveWidths(collectCurrentWidths(table));
    }
  });

  desktopResizeListener = typeof desktopResizer.onResize === 'function' ? desktopResizer.onResize : null;
  isDesktopResizeListenerAttached = !!desktopResizeListener;

  applySchemaMinimums(table);
  saveWidths(collectCurrentWidths(table));
}

function applyDesktopState(table: HTMLElement) {
  normalizeTableInlineWidths(table);
  applyWidthsToCols(table, loadSavedWidths());
  applySchemaMinimums(table);
  initDesktopResizer(table);
  attachDesktopResizeListener();
  syncDesktopGripPositions();
}

function applyStaticTableState(table: HTMLElement) {
  destroyDesktopResizer(table);
  detachDesktopResizeListener();
  normalizeTableInlineWidths(table);
  applyWidthsToCols(table, loadSavedWidths());
  applySchemaMinimums(table);
}

function bindResetButton(table: HTMLElement) {
  if (resetBound) return;
  const btn = document.getElementById('btn-est-reset-column-widths');
  if (!btn) return;

  btn.addEventListener('click', function () {
    clearSavedWidths();
    normalizeTableInlineWidths(table);
    applyWidthsToCols(table, {});
    applySchemaMinimums(table);
    saveWidths(collectCurrentWidths(table));
    syncDesktopGripPositions();
  });
  resetBound = true;
}

function syncViewportState(force?: boolean) {
  const table = getTable();
  if (!table || !isEstimateDocumentVisible()) return false;

  const nextMode = canUseDesktopResize() ? 'desktop' : 'static';
  if (!force && nextMode === lastViewportMode) {
    syncDesktopGripPositions();
    return true;
  }

  lastViewportMode = nextMode;
  if (nextMode === 'desktop') {
    applyDesktopState(table);
    return true;
  }

  applyStaticTableState(table);
  return true;
}

function initEstimateTableColumns(force?: boolean) {
  const table = getTable();
  if (!table) return false;

  bindResetButton(table);
  if (!isEstimateDocumentVisible()) return false;
  return syncViewportState(!!force);
}

function refreshEstimateTableColumns() {
  const table = getTable();
  if (!table || !isEstimateDocumentVisible()) return false;

  destroyDesktopResizer(table);
  lastViewportMode = null;
  return syncViewportState(true);
}

export function scheduleEstimateColumnRefresh() {
  window.requestAnimationFrame(function () {
    window.requestAnimationFrame(function () {
      refreshEstimateTableColumns();
    });
  });
}

function setExportMode(isExporting: boolean) {
  const table = getTable();
  if (!table) return;

  table.classList.toggle('erp-est-exporting', !!isExporting);
  const gripContainer = getGripContainer(table);
  if (gripContainer) {
    gripContainer.classList.toggle('erp-est-exporting', !!isExporting);
  }
}

/** 창 크기를 바꾸다 멈추면 그 너비에 맞춰 다시 단다. */
function watchWindow() {
  window.addEventListener('resize', function () { // perf-ok: watchingWindow 표시로 탭마다 한 번만 묶는다
    clearTimeout(viewportTimer);
    viewportTimer = window.setTimeout(function () {
      if (!isEstimateDocumentVisible()) return;
      refreshEstimateTableColumns();
    }, 150);
  });
}

/** 화면을 갈아 끼우면 표와 단추가 새것이므로 앞 화면의 손잡이는 잊고 처음부터 단다. */
export function startEstimateColumns(): void {
  detachDesktopResizeListener();
  desktopResizer = null;
  desktopResizeListener = null;
  lastViewportMode = null;
  resetBound = false;

  offer('initEstimateTableColumns', initEstimateTableColumns, { forOldScripts: true });
  offer('refreshEstimateTableColumns', refreshEstimateTableColumns, { forOldScripts: true });
  offer('scheduleEstimateColumnRefresh', scheduleEstimateColumnRefresh, { forOldScripts: true });
  offer('setEstimateTableExportMode', setExportMode, { forOldScripts: true });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
      initEstimateTableColumns(true);
    });
  } else {
    initEstimateTableColumns(true);
  }

  if (!watchingWindow) watchWindow();
  watchingWindow = true;
}
