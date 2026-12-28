/** 제품 · 규격 · 금액 칸을 고칠 때 문서에 넣는다. */
import type { Fields, Item } from './model';
import type { FieldInput } from './order-edits';
import { itemsList } from './order-values';
import { scheduleAutosave } from './save';
import { state } from './state';
import { updateDerivedAmounts } from './tabs';

export function applyItemFieldEdit(field: string, input: FieldInput): void {
  const item = itemsList()[state.activeItem];
  if (!item || typeof item !== "object") return;
  item[field] = input.value;
  if (field === "price") updateDerivedAmounts();
  scheduleAutosave();
}

// 숫자만 적는 금액 칸(예약금 · 할인 · 자유입력 금액). 자유입력 항목명 · 현금영수증 · 잔금 메모는
// 글이라서 order-edits.ts 의 applyFieldEdit 가 맡는다.
export function applyAmountEdit(key: string, input: FieldInput): void {
  const digits = String(input.value || "").replace(/[^0-9]/g, "");
  const n = digits ? parseInt(digits, 10) : 0;
  if (key === "deposit") state.amounts.deposit = n;
  else if (key === "discount") state.amounts.discount = n;
  else if (key === "free_amount") state.amounts.freeAmount = n;
  else return;
  updateDerivedAmounts();
  scheduleAutosave();
}

function indexOf(input: FieldInput, name: string): number {
  return parseInt(input.getAttribute(name) || "-1", 10);
}

/** 고친 규격 줄. 아직 없으면 그 자리까지 빈 줄을 채운다. */
function specRowAt(rows: Fields[], rowIdx: number): Fields {
  while (rows.length <= rowIdx) rows.push({});
  const found = rows[rowIdx];
  if (found && typeof found === "object") return found;
  const row: Fields = {};
  rows[rowIdx] = row;
  return row;
}

function specLine(row: Fields): string {
  return [row.spec_width, row.spec_depth, row.spec_height]
    .filter((size) => size != null && String(size).trim() !== "")
    .join("x");
}

// 첫 줄은 제품의 가로 · 세로 · 높이에도 적고, 모든 줄을 이은 글은 규격 칸에 적는다.
export function writeSpecText(item: Item, rows: Fields[]): void {
  const first = rows[0] || {};
  item.spec_width = first.spec_width || "";
  item.spec_depth = first.spec_depth || "";
  item.spec_height = first.spec_height || "";
  item.spec = rows.map(specLine).filter(Boolean).join(", ");
}

export function applySpecEdit(input: FieldInput, dim: string): void {
  const item = itemsList()[indexOf(input, "data-item-index")];
  if (!item || typeof item !== "object") return;
  if (!Array.isArray(item.spec_rows)) item.spec_rows = [];
  const rows = item.spec_rows as Fields[];
  const key = dim === "width" ? "spec_width" : dim === "depth" ? "spec_depth" : "spec_height";
  specRowAt(rows, indexOf(input, "data-row-index"))[key] = input.value;
  writeSpecText(item, rows);
}
