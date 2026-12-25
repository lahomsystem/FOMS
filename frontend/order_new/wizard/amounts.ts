/** 제품 값과 계약금을 셈해 보여 준다. */
import { collectProducts, readValue } from './collect';
import type { DraftItem, SaveDraft, WizardTotals } from './types';

const ESCAPED: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function esc(s: string | number | null | undefined): string {
  return String(s ?? "").replace(/[&<>"']/g, (mark) => ESCAPED[mark] ?? mark);
}

export function parseAmount(s: string | number | null | undefined): number {
  const n = parseInt(String(s || "").replace(/[^\d]/g, ""), 10);
  return isNaN(n) ? 0 : n;
}

function formatMoneyKRW(num: number): string {
  if (!Number.isFinite(num)) return "0원";
  return Math.round(num).toLocaleString("ko-KR") + "원";
}

export function formatDepositDisplay(num: number | null | undefined): string {
  if (num == null || !Number.isFinite(num) || num < 0) return "0원";
  return num.toLocaleString("ko-KR") + "원";
}

/** 제품 값을 아직 안 적었으면 계약금을 줄이지 않는다. 줄이면 먼저 적은 계약금이 사라진다. */
export function buildWizardTotals(items: Pick<DraftItem, 'price'>[], depositRaw: string): WizardTotals {
  const itemsTotal = items.reduce((sum, item) => sum + parseAmount(item.price), 0);
  const typed = parseAmount(depositRaw);
  const deposit = itemsTotal > 0 ? Math.min(typed, itemsTotal) : typed;
  return {
    items_total: itemsTotal,
    deposit_amount: deposit,
    balance_amount: Math.max(0, itemsTotal - deposit),
  };
}

export function recalcWizardAmounts(root: Element): WizardTotals {
  const depositRaw = readValue(root.querySelector<HTMLInputElement>("#wiz-deposit-amount"));
  const totals = buildWizardTotals(collectProducts(root), depositRaw);
  const totalEl = root.querySelector("#foms-wizard-items-total");
  if (totalEl) {
    totalEl.textContent = formatMoneyKRW(totals.items_total);
  }
  const balanceRow = root.querySelector<HTMLElement>("#foms-wizard-balance-row");
  if (balanceRow) {
    balanceRow.hidden = totals.items_total <= 0;
  }
  const balanceEl = root.querySelector("#foms-wizard-balance-amount");
  if (balanceEl) {
    balanceEl.textContent = formatMoneyKRW(totals.balance_amount);
  }
  return totals;
}

/** 커서를 옮긴다. 아이폰은 값을 바꾼 직후 커서를 맨 끝으로 돌려놓을 때가 있어 다음 프레임에 한 번 더 맞춘다. */
function applyAmountCaret(el: HTMLInputElement, pos: number): void {
  try {
    el.setSelectionRange(pos, pos);
  } catch {
    return; // 커서를 둘 수 없는 칸이면 그대로 둔다
  }
  window.requestAnimationFrame(() => {
    if (document.activeElement !== el || el.selectionStart === pos) return;
    try {
      el.setSelectionRange(pos, pos);
    } catch {
      // 커서를 못 옮겨도 적은 값은 그대로다
    }
  });
}

/** 고친 자리를 끝에서부터 세어 커서를 되돌린다. '원' 뒤에는 두지 않는다. */
function restoreAmountCaret(el: HTMLInputElement, prevValue: string, prevCaret: number | null): void {
  const caret = prevCaret ?? prevValue.length;
  const fromEnd = Math.max(1, prevValue.length - caret);
  applyAmountCaret(el, Math.max(0, el.value.length - fromEnd));
}

function caretAtEnd(el: HTMLInputElement): boolean {
  return el.selectionStart === el.selectionEnd && el.selectionStart === el.value.length;
}

/** 커서가 '원' 뒤에 있을 때 지우면 '원' 대신 마지막 숫자를 지운다. 지웠으면 true. */
function deleteAmountDigitBeforeSuffix(el: HTMLInputElement): boolean {
  if (!el.value.endsWith("원") || !caretAtEnd(el)) return false;
  const digits = el.value.replace(/[^0-9]/g, "");
  if (!digits) return false;
  const left = digits.slice(0, -1);
  el.value = left ? formatDepositDisplay(parseInt(left, 10)) : "";
  if (el.value) applyAmountCaret(el, el.value.length - 1);
  return true;
}

function formatTypedAmount(el: HTMLInputElement): void {
  const prevValue = el.value;
  const prevCaret = el.selectionStart;
  const digits = prevValue.replace(/[^0-9]/g, "");
  el.value = digits ? formatDepositDisplay(parseInt(digits, 10)) : "";
  if (digits) restoreAmountCaret(el, prevValue, prevCaret);
}

/** 금액 칸에 천 단위 쉼표와 '원'을 붙인다. 같은 칸에는 한 번만 묶는다. */
function bindWizardAmountInput(inputEl: HTMLInputElement, root: Element, scheduleSave: SaveDraft): void {
  if (inputEl.dataset.fomsWizardAmountBound === "1") return;
  inputEl.dataset.fomsWizardAmountBound = "1";
  const deleteDigit = (event: Event): void => {
    if (!deleteAmountDigitBeforeSuffix(inputEl)) return;
    recalcWizardAmounts(root);
    event.preventDefault();
  };
  inputEl.addEventListener("keydown", (event) => {
    if (event.key === "Backspace") deleteDigit(event);
  });
  inputEl.addEventListener("beforeinput", (event) => {
    if (event.inputType === "deleteContentBackward") deleteDigit(event);
  });
  inputEl.addEventListener("input", () => {
    formatTypedAmount(inputEl);
    recalcWizardAmounts(root);
    scheduleSave();
  });
}

export function bindWizardDepositInput(root: Element, scheduleSave: SaveDraft): void {
  const depositEl = root.querySelector<HTMLInputElement>("#wiz-deposit-amount");
  if (!depositEl) return;
  bindWizardAmountInput(depositEl, root, scheduleSave);
  if (depositEl.dataset.fomsWizardDepositBlurBound === "1") return;
  depositEl.dataset.fomsWizardDepositBlurBound = "1";
  depositEl.addEventListener("blur", () => {
    const { deposit_amount: deposit } = buildWizardTotals(collectProducts(root), depositEl.value);
    depositEl.value = deposit ? formatDepositDisplay(deposit) : "";
    recalcWizardAmounts(root);
  });
}

export function bindWizardPriceInputs(root: Element, scheduleSave: SaveDraft): void {
  root.querySelectorAll<HTMLInputElement>('[data-product-field="price"]').forEach((priceEl) => {
    bindWizardAmountInput(priceEl, root, scheduleSave);
  });
}
