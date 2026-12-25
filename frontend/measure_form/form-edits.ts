/** 양식의 칸을 고치는 손길을 듣고, 칸의 종류에 맞는 일로 넘긴다. */
import { coerceAmount, formatWon } from './amounts';
import { applyAmountEdit, applyItemFieldEdit, applySpecEdit } from './item-edits';
import type { Loose } from './model';
import { applyFieldEdit, withinForm } from './order-edits';
import type { FieldInput } from './order-edits';
import { confirmOrderFlagToggle } from './order-flags';
import { itemsList } from './order-values';
import { uploadFiles } from './photos';
import { scheduleAutosave } from './save';
import { state } from './state';
import { refreshJasuOnly } from './tabs';

/** 열린 주문의 양식에서 고친 칸. 양식 밖이거나 주문을 열지 않았으면 없다. */
function editedInput(event: Event): FieldInput | null {
  return state && withinForm(event.target) ? (event.target as FieldInput) : null;
}

/** 고르는 칸 · 체크 · 파일은 다 고른 뒤 change 에서 다룬다. */
function isPicked(input: FieldInput): boolean {
  return input.tagName === "SELECT" || ["checkbox", "radio", "file"].includes(input.type);
}

function editSpec(input: FieldInput, dim: string): void {
  applySpecEdit(input, dim);
  refreshJasuOnly();
  scheduleAutosave();
}

/** 글을 적는 동안 한 글자마다 문서에 넣는다. */
function onInput(event: Event): void {
  const input = editedInput(event);
  if (!input || isPicked(input)) return;
  const field = input.getAttribute("data-tmf-field");
  if (field) return applyFieldEdit(field, input);
  const itemField = input.getAttribute("data-tmf-itemfield");
  if (itemField) return applyItemFieldEdit(itemField, input);
  const amount = input.getAttribute("data-tmf-amount");
  if (amount) return applyAmountEdit(amount, input);
  const spec = input.getAttribute("data-tmf-spec");
  if (spec) editSpec(input, spec);
}

/** 고르거나 체크한 칸. 주문 표시는 한 번 더 묻고, 그만두면 저장도 하지 않는다. */
function applyPicked(input: HTMLInputElement | HTMLSelectElement): void {
  const field = input.getAttribute("data-tmf-field");
  if (field && confirmOrderFlagToggle(field, input)) applyFieldEdit(field, input);
}

/** 금액 칸에 넣어 둔 숫자. 금액 칸이 아니면 없다. */
function storedAmount(input: FieldInput): Loose | undefined {
  if (input.getAttribute("data-tmf-itemfield") === "price") return coerceAmount(itemsList()[state.activeItem]?.price);
  const { deposit, discount, freeAmount } = state.amounts;
  switch (input.getAttribute("data-tmf-amount")) {
    case "deposit": return deposit;
    case "discount": return discount;
    case "free_amount": return freeAmount;
    default: return undefined;
  }
}

/** 고르기를 마쳤거나 칸을 떠났을 때. 금액 칸은 쉼표를 넣어 다시 적는다. */
function onChange(event: Event): void {
  const input = editedInput(event);
  if (!input) return;
  if (input.type === "file" && input.getAttribute("data-tmf-upload")) {
    void uploadFiles(input as HTMLInputElement);
    return;
  }
  if (input.tagName === "SELECT" || input.type === "checkbox") {
    applyPicked(input as HTMLInputElement | HTMLSelectElement);
    return;
  }
  const stored = storedAmount(input);
  if (stored !== undefined) input.value = Number(stored) > 0 ? formatWon(stored) : "";
}

/** 양식의 칸을 고치는 일을 듣기 시작한다. 화면을 떠나면 거둔다. */
export function startEdits(leaving: AbortSignal): void {
  document.addEventListener("input", onInput, { signal: leaving });
  document.addEventListener("change", onChange, { signal: leaving });
}
