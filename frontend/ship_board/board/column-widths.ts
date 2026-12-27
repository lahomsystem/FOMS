/** 표의 칸 너비. 직원이 바꾼 너비는 이 브라우저에 기억해 둔다. */

interface Column {
  /** 처음 너비. */
  usual: number;
  /** 끌어서 줄일 수 있는 가장 좁은 너비. */
  least: number;
}

const COLUMNS: Record<string, Column> = {
  detail: { usual: 60, least: 48 },
  customer: { usual: 90, least: 80 },
  orderer: { usual: 110, least: 80 },
  product: { usual: 100, least: 60 },
  spec: { usual: 106, least: 70 },
  /** 상차지 단추 묶음이 한 줄에 들어가는 너비다. */
  load: { usual: 78, least: 70 },
  address: { usual: 278, least: 180 },
  construction_time: { usual: 150, least: 140 },
  /** 가장 긴 표시인 '출고 준비 완료'가 한 줄에 들어가는 너비다. */
  ready: { usual: 132, least: 112 },
  drawing_managers: { usual: 170, least: 150 },
  construction_workers: { usual: 170, least: 150 },
  manager: { usual: 95, least: 95 },
};

/** 끌어도 너비가 바뀌지 않는 칸. */
const FIXED = 'load';
const STORAGE = 'foms.shipmentDashboard.columnWidths.v2';

export type Widths = Record<string, number>;

const colsOf = (table: Element): NodeListOf<HTMLElement> => table.querySelectorAll('colgroup col[data-col-key]');

/** 기억해 둔 너비. 읽지 못하면 처음 너비로 그리도록 빈 값을 준다. */
export function savedWidths(): Widths {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(STORAGE) ?? '{}');
    return saved && typeof saved === 'object' ? saved as Widths : {};
  } catch (error) {
    console.warn('기억해 둔 칸 너비를 읽지 못했습니다.', error);
    return {};
  }
}

/** 지금 보이는 칸 너비를 모두 기억한다. */
export function rememberWidths(table: Element): void {
  const widths: Widths = {};
  for (const col of colsOf(table)) {
    const width = parseInt(col.style.width, 10);
    if (!Number.isNaN(width)) widths[col.dataset.colKey ?? ''] = width;
  }
  try {
    localStorage.setItem(STORAGE, JSON.stringify(widths));
  } catch (error) {
    console.warn('칸 너비를 기억해 두지 못했습니다.', error);
  }
}

export function forgetWidths(): void {
  try {
    localStorage.removeItem(STORAGE);
  } catch (error) {
    console.warn('기억해 둔 칸 너비를 지우지 못했습니다.', error);
  }
}

/** 기억한 너비가 없는 칸은 처음 너비로 그린다. */
export function applyWidths(table: Element, widths: Widths): void {
  for (const col of colsOf(table)) {
    const key = col.dataset.colKey ?? '';
    const column = COLUMNS[key];
    if (column) col.style.width = `${widths[key] ?? column.usual}px`;
  }
}

/** 끌어서 너비를 바꿀 수 있는 칸이면 그 칸과 너비 규칙을 준다. */
export function resizable(table: Element, key: string): { col: HTMLElement; column: Column } | null {
  const column = COLUMNS[key];
  const col = [...colsOf(table)].find(({ dataset }) => dataset.colKey === key);
  return column && col && key !== FIXED ? { col, column } : null;
}
