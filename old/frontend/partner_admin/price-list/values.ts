/** 단가표에서 값과 줄을 찾고, 새 줄에 계산 정보를 붙인다. */
import type { Category, Cell, Item, Row } from './model';
import { state } from './page';

export function clone<T>(value: T): T { return JSON.parse(JSON.stringify(value)); }

/** 줄의 금액. 비어 있으면 null 이고, 숫자로 읽히지 않으면 적힌 글을 그대로 돌려준다. */
export function priceOf(row: Row, item: Item): Cell {
  const v = row.cells[item.price_col];
  if (v === '' || v == null) return null;
  const n = typeof v === 'number' ? v : parseInt(String(v).replace(/[,\s원]/g, ''), 10);
  return isNaN(n) ? v : n;
}

export function fmt(v: Cell | undefined): string { return typeof v === 'number' ? v.toLocaleString('ko-KR') : (v == null ? '' : String(v)); }

/** 지금 쓰는 판과 막 불러온 단가표만 고칠 수 있다. 옛 판은 볼 수만 있다. */
export function editable(): boolean { return !!state.sheet && (!state.viewing || state.viewing.status === 'ACTIVE' || !!state.imported); }

export function eachItem(fn: (row: Row, item: Item) => void): void {
  (state.sheet ? state.sheet.categories : []).forEach(function (cat) {
    cat.rows.forEach(function (row) { row.items.forEach(function (item) { fn(row, item); }); });
  });
}

export function findRow(target: Item): Row | null {
  let found = null as Row | null;
  eachItem(function (row, item) { if (item === target) found = row; });
  return found;
}

export function addItem(row: Row, col: number, cat: Category): void {
  state.sheet!.seq = (state.sheet!.seq || 0) + 1;
  const product = /기본 제품/.test(cat.title || '');
  row.items.push({ key: 'r' + state.sheet!.seq, name_col: col, price_col: col + 1, role: product ? 'product' : 'option',
                   unit: product ? '자' : '개', kind: product ? 'ja' : 'count', cond: {}, partner_label: '',
                   pick_names: [], for_products: [], pickable: true });
}
