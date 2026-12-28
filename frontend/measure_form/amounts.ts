/** 금액 셈과 자유 입력 글. */
import type { Amounts, Fields, Item, Loose, OrderDoc } from './model';
import { itemsList } from './order-values';
import { state } from './state';

export function deepClone(obj: OrderDoc | null | undefined): OrderDoc {
  try {
    return obj == null ? {} : JSON.parse(JSON.stringify(obj));
  } catch (e) {
    return {};
  }
}

// 숫자 · 글자 · {amount} 묶음을 모두 정수로 바꾼다. 예전 주문에는 예약금이 묶음으로 저장된 것이 있다.
export function coerceAmount(v: unknown): number {
  if (v == null) return 0;
  if (typeof v === "object") v = (v as Fields).amount != null ? (v as Fields).amount : (v as Fields).raw;
  const n = parseInt(String(v == null ? "" : v).replace(/[^0-9-]/g, ""), 10);
  return isNaN(n) ? 0 : n;
}

export function formatWon(n: Loose | undefined): string {
  try {
    return ((n || 0) as number).toLocaleString("ko-KR");
  } catch (e) {
    return String(n || 0);
  }
}

// 값이 비면 '상담'으로 채운다. 컴퓨터 화면의 주문 편집과 같다.
export function defaultConsult(v: unknown): string {
  const s = String(v == null ? "" : v).trim();
  return s ? s : "상담";
}

// '1200+600'처럼 이어 적은 가로를 모두 더한다(mm). 서버의 eval_spec_width_mm 과 셈이 같아야 한다.
function evalSpecWidthMm(value: unknown): number {
  if (value == null) return 0;
  let s = String(value).trim();
  if (!s) return 0;
  s = s.replace(/\([^)]*\)/g, "");
  let total = 0;
  let matched = false;
  s.split(/[+,]/).forEach(function (term) {
    const m = term.match(/[\d.]+/);
    if (!m) return;
    const n = parseFloat(m[0]);
    if (!isNaN(n)) {
      total += n;
      matched = true;
    }
  });
  return matched ? total : 0;
}

// 제품의 자수. 규격 줄마다 가로를 더해 300으로 나누고 소수 한 자리까지 적는다. 보여 주기만 하고 저장하지 않는다.
export function itemJasuDisplay(item: Item | null | undefined): string {
  if (!item || typeof item !== "object") return "";
  const rows = Array.isArray(item.spec_rows) ? item.spec_rows : [];
  let totalW = 0;
  rows.forEach(function (row: Fields | null) {
    if (row && typeof row === "object") {
      totalW += evalSpecWidthMm(row.spec_width != null ? row.spec_width : row.w);
    }
  });
  if (!totalW) return "";
  return String(Math.round((totalW / 300) * 10) / 10);
}

// ── 금액과 자유 입력. 컴퓨터 화면의 erp-order-shared.js 와 셈이 같아야 한다 ──────
export function resolveDepositAmount(sd: OrderDoc | null | undefined): number {
  sd = sd || {};
  const payment = sd.payment || {};
  const legacy = (sd.payments || {}) as Fields;
  const modern = coerceAmount(payment.deposit);
  if (modern > 0) return modern;
  return coerceAmount(legacy.deposit);
}

export function resolveDiscountAmount(sd: OrderDoc | null | undefined): number {
  sd = sd || {};
  const payment = sd.payment || {};
  const totals = sd.totals || {};
  const modern = coerceAmount(payment.discount);
  if (modern > 0) return modern;
  return coerceAmount(totals.discount_amount);
}

// 예전 주문은 값을 `payments` 아래에 글자나 {value, raw} 묶음으로 저장했다.
function olderText(older: unknown): string {
  if (older && typeof older === "object") {
    return String((older as Fields).value || (older as Fields).raw || "").trim();
  }
  return String(older || "").trim();
}

// `payment` 에 칸이 있으면 비어 있어도 그 값을 쓴다. 직원이 일부러 지운 것이다.
function paymentText(sd: OrderDoc | null | undefined, key: string): string {
  const doc = sd || {};
  const payment = doc.payment || {};
  if (Object.prototype.hasOwnProperty.call(payment, key)) return String(payment[key] || "").trim();
  return olderText(((doc.payments || {}) as Fields)[key]);
}

export function resolveCashReceipt(sd: OrderDoc | null | undefined): string {
  return paymentText(sd, "cash_receipt");
}

export function resolveBalanceNote(sd: OrderDoc | null | undefined): string {
  sd = sd || {};
  const payment = sd.payment || {};
  if (Object.prototype.hasOwnProperty.call(payment, "balance_note")) {
    return String(payment.balance_note || "").trim();
  }
  return "";
}

export function resolveFreeInputText(sd: OrderDoc | null | undefined): string {
  return paymentText(sd, "free_input");
}

// 저장된 자유 입력 글을 이름과 금액으로 나눈다. 빈 줄을 건너뛰고 첫 줄만 본다.
export function splitFreeInputForForm(stored: unknown): { text: string; amount: number } {
  const raw = String(stored || "").trim();
  if (!raw) return { text: "", amount: 0 };
  const lines = raw.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
  let first = "";
  for (let i = 0; i < lines.length; i += 1) {
    const line = String(lines[i] || "").trim();
    if (line) {
      first = line;
      break;
    }
  }
  if (!first) return { text: "", amount: 0 };
  const colonMatch = first.match(/^(.+?)[:：]\s*(.+)$/);
  if (colonMatch) {
    return { text: (colonMatch[1] as string).trim(), amount: coerceAmount(colonMatch[2]) };
  }
  const asAmount = coerceAmount(first);
  if (asAmount > 0 && String(first).replace(/[^0-9]/g, "").length >= String(asAmount).length) {
    return { text: "", amount: asAmount };
  }
  return { text: first, amount: 0 };
}

// 둘째 줄부터의 추가 항목. 이 화면에서는 고치지 않고 그대로 다시 저장한다. 버리면 주문 금액이 줄어든다.
export function freeInputRest(stored: unknown): string {
  return String(stored || "").split(/\r\n|\r|\n/).map((line) => line.trim()).filter(Boolean).slice(1).join("\n");
}

export function freeInputTotal(a: Pick<Amounts, "freeAmount" | "freeRest">): number {
  return (a.freeRest || "").split("\n").reduce((sum, line) => sum + coerceAmount(line.replace(/^[^:：]+[:：]/, "")), coerceAmount(a.freeAmount));
}

export function freeInputStored(a: Pick<Amounts, "freeText" | "freeAmount" | "freeRest">): string {
  return [buildFreeInputStored(a.freeText, a.freeAmount), a.freeRest].filter(Boolean).join("\n");
}

// 이름과 금액을 저장할 자유 입력 글 하나로 잇는다.
export function buildFreeInputStored(text: unknown, amount: unknown): string {
  const label = String(text || "").trim();
  const amt = coerceAmount(amount);
  if (!label && amt <= 0) return "";
  if (!label) return formatWon(amt);
  if (amt <= 0) return label;
  return label + " : " + formatWon(amt);
}

/** 주문 문서의 `totals` 에 그대로 저장하는 금액. */
export interface Totals extends Fields {
  items_total: number;
  free_input_amount: number;
  contract_total: number;
  deposit_amount: number;
  discount_amount: number;
  balance_amount: number;
  final_amount: number;
  shipping_price: number;
}

// 총액 = 제품 합계 + 자유 입력, 잔금 = 총액 - 예약금 - 할인, 출고가 = 총액 - 할인.
export function buildTotals(itemsTotal: unknown, deposit: unknown, discount: unknown, freeInput: unknown): Totals {
  const itemsSubtotal = coerceAmount(itemsTotal);
  const free = coerceAmount(freeInput);
  const total = itemsSubtotal + free;
  const dep = coerceAmount(deposit);
  const disc = coerceAmount(discount);
  const balance = Math.max(0, total - dep - disc);
  const shipping = Math.max(0, total - disc);
  return {
    items_total: itemsSubtotal,
    free_input_amount: free,
    contract_total: total,
    deposit_amount: dep,
    discount_amount: disc,
    balance_amount: balance,
    final_amount: balance,
    shipping_price: shipping,
  };
}

// 제품 금액의 합계. 제품 금액은 적은 글자 그대로 들어 있어 숫자로 바꿔 더한다.
export function sumItemsTotal(): number {
  let sum = 0;
  itemsList().forEach(function (item) {
    if (item && typeof item === "object") sum += coerceAmount(item.price);
  });
  return sum;
}

/** 예약금 · 잔금을 확인한 기록. 이 양식에서는 고치지 않고 받은 그대로 다시 보낸다. */
export function confirmationsOf(payment: Fields): Fields {
  return {
    deposit_confirmed: !!payment.deposit_confirmed,
    deposit_confirmed_at: payment.deposit_confirmed_at || null,
    deposit_confirmed_by: payment.deposit_confirmed_by || null,
    deposit_confirmed_by_user_id: payment.deposit_confirmed_by_user_id || null,
    balance_confirmed: !!payment.balance_confirmed,
    balance_confirmed_at: payment.balance_confirmed_at || null,
    balance_confirmed_by: payment.balance_confirmed_by || null,
    balance_confirmed_by_user_id: payment.balance_confirmed_by_user_id || null,
    balance_method: payment.balance_method || null,
    balance_method_text: payment.balance_method_text || null,
  };
}

// 금액을 다시 셈해 주문 문서에 적는다. 컴퓨터 화면처럼 셈한 금액을 저장할 때 함께 보낸다.
export function recomputeTotals(): Totals {
  if (!state) return buildTotals(0, 0, 0, 0);
  const a = state.amounts || {};
  const totals = buildTotals(sumItemsTotal(), a.deposit, a.discount, freeInputTotal(a));
  state.structured.totals = totals;
  state.structured.payment = {
    deposit: totals.deposit_amount,
    discount: totals.discount_amount,
    free_input: freeInputStored(a),
    cash_receipt: String(a.cashReceipt || ""),
    balance_note: String(a.balanceNote || "").trim(),
    ...confirmationsOf(state.paymentBase || {}),
  };
  return totals;
}
