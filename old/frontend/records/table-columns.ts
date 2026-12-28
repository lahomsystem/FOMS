/**
 * 보안 로그와 파일 열람 기록에서 머리글 사이를 끌어 칸 폭을 바꾼다. 바꾼 폭은 이 브라우저에 남긴다.
 * 마우스가 있는 넓은 화면에서만 켠다. 터치 화면이나 좁은 화면에서는 끄는 손잡이가 오히려 거치적거린다.
 */
import { stopWhenRemoved } from '../shell/screen';

const WIDE_ENOUGH = 992;
const HAS_MOUSE = '(hover: hover) and (pointer: fine)';
const KEPT_UNDER = 'foms.auditTable.columnWidths.';
const NARROWEST = 60;
const RESIZE_WAIT_MS = 200;
const HEADERS = 'thead tr:first-child > th';

interface ResizerOptions {
  resizeMode: 'fit';
  liveDrag: boolean;
  minWidth: number;
  headerOnly: boolean;
  partialRefresh: boolean;
  serialize: boolean;
  onResize: () => void;
  widths?: number[];
}

type Resizer = new (table: HTMLTableElement, options: ResizerOptions) => object;

/** 공용 스크립트(column-resizer.js)는 싣는 방법에 따라 생성자를 바로 올리기도 하고 `default` 에 담아 올리기도 한다. */
type WithResizer = Window & { ColumnResizer?: Resizer | { default: Resizer } };

export function startColumns(table: HTMLTableElement): void {
  if (canResize() && attach(table)) return;
  const stopWaiting = whenResized(() => {
    if (canResize() && attach(table)) stopWaiting();
  });
  stopWhenRemoved(table, [stopWaiting]);
}

function canResize(): boolean {
  return window.innerWidth >= WIDE_ENOUGH && window.matchMedia(HAS_MOUSE).matches;
}

/** 창 크기를 바꾸다 멈추면 부른다. 돌려준 함수를 부르면 그만둔다. */
function whenResized(run: () => void): () => void {
  let timer = 0;
  const wait = (): void => {
    window.clearTimeout(timer);
    timer = window.setTimeout(run, RESIZE_WAIT_MS);
  };
  window.addEventListener('resize', wait);
  return () => {
    window.clearTimeout(timer);
    window.removeEventListener('resize', wait);
  };
}

/** 표에 끄는 손잡이를 단다. 공용 스크립트가 실리지 않았으면 달지 못한다. */
function attach(table: HTMLTableElement): boolean {
  const loaded = (window as WithResizer).ColumnResizer;
  if (!loaded) return false;
  const ColumnResizer = 'default' in loaded ? loaded.default : loaded;
  // 공용 스크립트가 표를 id 로 알아본다.
  if (!table.id) table.id = 'audit-table-0';
  const widths = keptWidths(table);
  new ColumnResizer(table, {
    resizeMode: 'fit',
    liveDrag: true,
    minWidth: NARROWEST,
    headerOnly: false,
    partialRefresh: true,
    serialize: false,
    onResize: () => { keepWidths(table); },
    ...(widths && { widths }),
  });
  table.classList.add('foms-audit-table--resizable');
  return true;
}

function keyOf(table: HTMLTableElement): string {
  return `${KEPT_UNDER}${table.dataset.fomsResizableTable || 'default'}`;
}

/** 남겨 둔 폭. 없거나 깨졌거나 칸 수가 달라졌으면 null 이고, 그러면 처음 폭을 쓴다. */
function keptWidths(table: HTMLTableElement): number[] | null {
  try {
    const kept: unknown = JSON.parse(window.localStorage.getItem(keyOf(table)) ?? 'null');
    if (!Array.isArray(kept) || kept.length !== table.querySelectorAll(HEADERS).length) return null;
    return kept.every((width) => Number.isFinite(width) && width >= NARROWEST) ? kept : null;
  } catch {
    // 저장 공간을 막아 둔 브라우저이거나 남은 글이 깨졌다.
    return null;
  }
}

function keepWidths(table: HTMLTableElement): void {
  const widths = Array.from(table.querySelectorAll(HEADERS), (header) => Math.round(header.getBoundingClientRect().width));
  try {
    window.localStorage.setItem(keyOf(table), JSON.stringify(widths));
  } catch {
    // 저장 공간을 막아 둔 브라우저에서는 이 화면을 보는 동안만 폭이 유지된다.
    return;
  }
}
