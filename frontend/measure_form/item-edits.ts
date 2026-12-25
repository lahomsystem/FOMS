/** 제품 · 규격 · 금액 칸을 고칠 때 문서에 넣는다. */
import { itemsList } from './order-values';
import { scheduleAutosave } from './save';
import { state } from './state';
import { updateDerivedAmounts } from './tabs';

function applyItemFieldEdit(field, input) {
  const item = itemsList()[state.activeItem];
  if (!item || typeof item !== "object") return;
  if (field === "price") {
    item.price = input.value;
    updateDerivedAmounts();
  } else {
    item[field] = input.value;
  }
  scheduleAutosave();
}

// 숫자 금액 필드(예약금/할인/자유입력 금액). 자유입력 항목명·현금영수증·잔금 메모는 텍스트라
// data-tmf-field(__free_text__ 등)로 applyFieldEdit 가 처리한다.
function applyAmountEdit(key, input) {
  const digits = String(input.value || "").replace(/[^0-9]/g, "");
  const n = digits ? parseInt(digits, 10) : 0;
  if (key === "deposit") state.amounts.deposit = n;
  else if (key === "discount") state.amounts.discount = n;
  else if (key === "free_amount") state.amounts.freeAmount = n;
  else return;
  updateDerivedAmounts();
  scheduleAutosave();
}

function applySpecEdit(input, dim) {
  const itemIdx = parseInt(input.getAttribute("data-item-index") || "-1", 10);
  const rowIdx = parseInt(input.getAttribute("data-row-index") || "-1", 10);
  const list = itemsList();
  const item = list[itemIdx];
  if (!item || typeof item !== "object") return;
  if (!Array.isArray(item.spec_rows)) item.spec_rows = [];
  while (item.spec_rows.length <= rowIdx) item.spec_rows.push({});
  let row = item.spec_rows[rowIdx];
  if (!row || typeof row !== "object") {
    row = {};
    item.spec_rows[rowIdx] = row;
  }
  const key = dim === "width" ? "spec_width" : dim === "depth" ? "spec_depth" : "spec_height";
  row[key] = input.value;
  // erpCollectStructured 파생 미러링: 첫 행을 spec_width/depth/height 로, spec 원문(WxDxH, 행은 ', ') 재생성.
  const first = item.spec_rows[0] || {};
  item.spec_width = first.spec_width || "";
  item.spec_depth = first.spec_depth || "";
  item.spec_height = first.spec_height || "";
  const lines = item.spec_rows
    .map(function (r) {
      return [r.spec_width, r.spec_depth, r.spec_height]
        .filter(function (val) {
          return val != null && String(val).trim() !== "";
        })
        .join("x");
    })
    .filter(Boolean);
  item.spec = lines.join(", ");
}
