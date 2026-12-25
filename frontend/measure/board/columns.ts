/** 넓은 화면에서 실측 표의 열 너비를 끌어 바꾸게 하고, 처음 너비로 되돌리는 단추를 잇는다. */

import { listen } from '../../shell/listen';
import {
  applySchemaMinimums, applyWidthsToCols, clearDesktopWidths, ignoreBlocked, loadDesktopWidths, saveDesktopWidths
} from './column-widths';

const TABLE_ID = 'measurement-dashboard-table';
const DESKTOP_BREAKPOINT = 992;
const DESKTOP_POINTER_QUERY = '(hover: hover) and (pointer: fine)';
const VIEWPORT_WAIT_MS = 120;

/** 열 손잡이를 붙이는 바깥 도구(static/js/runtime/column-resizer.js). */
type Resizer = { onResize?: () => void; destroy?: () => void };
type ResizerConstructor = new (table: HTMLElement, options: Record<string, unknown>) => Resizer;
type WithResizer = { ColumnResizer?: ResizerConstructor & { default?: ResizerConstructor } };

let desktopResizer: Resizer | null = null;

function canUseDesktopResize(): boolean {
  if (window.innerWidth <= DESKTOP_BREAKPOINT) return false;
  if (typeof window.matchMedia !== 'function') return true;
  return window.matchMedia(DESKTOP_POINTER_QUERY).matches;
}

function clearLibrarySessionStore(): void {
  ignoreBlocked(() => { sessionStorage.removeItem(TABLE_ID); });
}

function normalizeTableInlineWidths(table: HTMLElement): void {
  table.style.width = '';
  table.style.minWidth = '';
}

function getResizerConstructor(): ResizerConstructor | null {
  const { ColumnResizer } = window as WithResizer;
  if (!ColumnResizer) return null;
  return ColumnResizer.default || ColumnResizer;
}

function syncDesktopGripPositions(): void {
  desktopResizer?.onResize?.();
}

/**
 * 손잡이를 떼어 낸다. 바깥 도구는 만들 때 창 크기 이벤트에 onResize 를 걸고 destroy() 로도 거두지 않아서
 * 여기서 직접 거둔다.
 */
function destroyDesktopResizer(): void {
  if (!desktopResizer) return;
  if (desktopResizer.onResize) window.removeEventListener('resize', desktopResizer.onResize);
  try {
    desktopResizer.destroy?.();
  } catch (error) {
    console.debug('열 손잡이를 떼지 못함:', error);
  }
  desktopResizer = null;
}

function initDesktopResizer(table: HTMLElement): void {
  if (desktopResizer) return;

  const ResizerCtor = getResizerConstructor();
  if (!ResizerCtor) return;

  clearLibrarySessionStore();
  desktopResizer = new ResizerCtor(table, {
    resizeMode: 'overflow',
    liveDrag: true,
    minWidth: 56,
    headerOnly: true,
    removePadding: false,
    serialize: false,
    draggingClass: 'measurement-col-resizer-active',
    gripInnerHtml: '<div class="measurement-col-resizer-grip"></div>',
    onResize: function () {
      applySchemaMinimums(table);
      saveDesktopWidths(table);
    }
  });

  applySchemaMinimums(table);
  saveDesktopWidths(table);
}

function applyDesktopState(table: HTMLElement): void {
  normalizeTableInlineWidths(table);
  applyWidthsToCols(table, loadDesktopWidths());
  initDesktopResizer(table);
  syncDesktopGripPositions();
}

function applyStaticTableState(table: HTMLElement): void {
  destroyDesktopResizer();
  normalizeTableInlineWidths(table);
  applyWidthsToCols(table, loadDesktopWidths());
  applySchemaMinimums(table);
}

function resetWidths(table: HTMLElement): void {
  clearDesktopWidths();
  normalizeTableInlineWidths(table);
  applyWidthsToCols(table, {});
  applySchemaMinimums(table);
  saveDesktopWidths(table);
  syncDesktopGripPositions();
}

/** 표가 있으면 열 너비를 맞춘다. leaving 이 울리면 손잡이와 창 이벤트를 거둔다. */
export function startColumns(leaving: AbortSignal): void {
  const table = document.getElementById(TABLE_ID);
  if (!table) return;

  let isDesktop = canUseDesktopResize();
  const applyState = (): void => { (isDesktop ? applyDesktopState : applyStaticTableState)(table); };
  let viewportTimer = 0;
  listen(leaving, window, 'resize', function () {
    window.clearTimeout(viewportTimer);
    viewportTimer = window.setTimeout(function () {
      if (canUseDesktopResize() === isDesktop) return;
      isDesktop = !isDesktop;
      applyState();
    }, VIEWPORT_WAIT_MS);
  });
  // 글꼴이 실리면 표의 폭이 조금 바뀐다. 손잡이를 바뀐 폭에 다시 맞춘다.
  void document.fonts?.ready.then(() => { if (!leaving.aborted) syncDesktopGripPositions(); });

  leaving.addEventListener('abort', function () {
    window.clearTimeout(viewportTimer);
    destroyDesktopResizer();
  });

  document.getElementById('btn-reset-measurement-column-widths')?.addEventListener('click', () => { resetWidths(table); });
  applyState();
}
