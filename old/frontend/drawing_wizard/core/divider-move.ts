/** 표의 줄 하나를 옮길 수 있는 데까지 옮기기. */
import { COL_MIN_GAP, LAYOUT_DEFAULT, ROW_MIN_GAP, TBL_X0, TBL_X1, TBL_Y1, TOP_MIN } from './config';
import { currentSheet } from './history';
import { clamp, isFiniteNum, sanitizeLayout } from './rules';
import type { Divider, Point, SheetForm, TableLayout } from './types';

/** 줄 하나를 옮긴다. 이웃한 줄이나 테두리에 너무 붙지 않는 데까지만 간다. 세로줄은 x, 가로줄은 y 만 쓴다. */
export function commitDividerMove(d: Divider, logical: Partial<Point>): void {
  const lay = layoutToEdit(currentSheet()!.form);
  if (d.kind === 'col') {
    moveColumn(lay, d.idx!, logical.x!);
  } else if (d.kind === 'addr') {
    lay.addr = Math.round(clamp(logical.x!, TBL_X0 + COL_MIN_GAP, lay.cols[2]! - COL_MIN_GAP));
  } else if (d.kind === 'top') {
    lay.top = Math.round(clamp(logical.y!, TOP_MIN, lay.rows[0]! - ROW_MIN_GAP));
  } else {
    moveRow(lay, d.idx!, logical.y!);
  }
}

/** 시트의 줄 자리. 없으면 기본 자리를 만들어 넣고, 예전에 저장해 윗줄이 없으면 채운다. */
function layoutToEdit(form: SheetForm): TableLayout {
  let lay = form.layout;
  if (!lay || !lay.cols) { lay = form.layout = sanitizeLayout(lay); }
  if (!isFiniteNum(lay.top)) { lay.top = LAYOUT_DEFAULT.top; }
  return lay;
}

function moveColumn(lay: TableLayout, i: number, x: number): void {
  let lo = (i === 0 ? TBL_X0 : lay.cols[i - 1]!) + COL_MIN_GAP;
  const hi = (i === 7 ? TBL_X1 : lay.cols[i + 1]!) - COL_MIN_GAP;
  if (i === 2) { lo = Math.max(lo, lay.addr + COL_MIN_GAP); }   // 셋째 줄은 주소 칸 이름의 오른쪽에 있어야 한다
  lay.cols[i] = Math.round(clamp(x, lo, hi));
}

function moveRow(lay: TableLayout, j: number, y: number): void {
  const lo = (j === 0 ? lay.top : lay.rows[j - 1]!) + ROW_MIN_GAP;
  const hi = (j === 2 ? TBL_Y1 : lay.rows[j + 1]!) - ROW_MIN_GAP;
  lay.rows[j] = Math.round(clamp(y, lo, hi));
}
