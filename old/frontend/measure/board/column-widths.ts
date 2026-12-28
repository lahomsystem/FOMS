/** 실측 표의 열 너비를 재고 · 맞추고 · 브라우저에 남긴다. */

const DESKTOP_STORAGE_KEY = 'foms.measurementDashboard.columnWidths.v2';

type ColumnSize = { defaultWidth: number; minWidth: number };
type ColumnElements = { col: HTMLElement | null; th: HTMLElement | null };
/** 열 이름 → 너비(px). */
export type Widths = Record<string, number>;

const MEASUREMENT_COLUMN_SCHEMA: Record<string, ColumnSize> = {
  detail:           { defaultWidth: 70,  minWidth: 56 },
  customer:         { defaultWidth: 120, minWidth: 96 },
  orderer:          { defaultWidth: 110, minWidth: 90 },
  address:          { defaultWidth: 190, minWidth: 150 },
  phone:            { defaultWidth: 130, minWidth: 110 },
  meas_time:        { defaultWidth: 110, minWidth: 90 },
  product:          { defaultWidth: 190, minWidth: 150 },
  manager:          { defaultWidth: 200, minWidth: 150 }
};

function getColumnElements(table: HTMLElement, colKey: string): ColumnElements {
  return {
    col: table.querySelector<HTMLElement>('colgroup col[data-col-key="' + colKey + '"]'),
    th: table.querySelector<HTMLElement>('thead th[data-col-key="' + colKey + '"]')
  };
}

function getColumnWidth({ col, th }: ColumnElements): number {
  const styleWidth = col ? parseFloat(col.style.width) : NaN;
  if (!isNaN(styleWidth)) return styleWidth;

  const target = col || th;
  return target ? target.getBoundingClientRect().width : NaN;
}

function setColumnWidth({ col, th }: ColumnElements, { minWidth }: ColumnSize, widthPx: number): void {
  if (!col || !th) return;

  const nextWidth = String(Math.max(minWidth, Math.round(widthPx))) + 'px';
  col.style.width = nextWidth;
  th.style.width = nextWidth;
  th.style.minWidth = nextWidth;
  th.style.maxWidth = nextWidth;
}

/** 열마다 남긴 너비를, 없으면 처음 너비를 준다. */
export function applyWidthsToCols(table: HTMLElement, widths: Widths): void {
  Object.entries(MEASUREMENT_COLUMN_SCHEMA).forEach(function ([key, size]) {
    setColumnWidth(getColumnElements(table, key), size, widths[key] ?? size.defaultWidth);
  });
}

function collectCurrentWidths(table: HTMLElement): Widths {
  const widths: Widths = {};

  Object.keys(MEASUREMENT_COLUMN_SCHEMA).forEach(function (key) {
    const width = getColumnWidth(getColumnElements(table, key));
    if (!isNaN(width)) {
      widths[key] = Math.round(width);
    }
  });

  return widths;
}

/** 가장 좁은 너비보다 좁아진 열을 그 너비로 넓힌다. */
export function applySchemaMinimums(table: HTMLElement): void {
  Object.entries(MEASUREMENT_COLUMN_SCHEMA).forEach(function ([key, size]) {
    const columnEls = getColumnElements(table, key);
    const currentWidth = getColumnWidth(columnEls);
    if (!isNaN(currentWidth) && currentWidth < size.minWidth) {
      setColumnWidth(columnEls, size, size.minWidth);
    }
  });
}

export function loadDesktopWidths(): Widths {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(DESKTOP_STORAGE_KEY) ?? '{}');
    return parsed && typeof parsed === 'object' ? parsed as Widths : {};
  } catch {
    return {};
  }
}

/** 지금 너비를 남긴다. 브라우저가 막으면 남기지 않고 넘어간다. */
export function saveDesktopWidths(table: HTMLElement): void {
  ignoreBlocked(() => { localStorage.setItem(DESKTOP_STORAGE_KEY, JSON.stringify(collectCurrentWidths(table))); });
}

export function clearDesktopWidths(): void {
  ignoreBlocked(() => { localStorage.removeItem(DESKTOP_STORAGE_KEY); });
}

/** 저장 공간을 막아 둔 브라우저에서도 열 너비 맞추기는 이어서 한다. */
export function ignoreBlocked(run: () => void): void {
  try {
    run();
  } catch (error) {
    console.debug('열 너비 기록을 쓰지 못함:', error);
  }
}
