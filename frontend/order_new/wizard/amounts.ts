/** 제품 값과 계약금을 셈해 보여 준다. */
import { collectProducts, readValue } from './collect';

export function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}

export function parseAmount(s) {
  const n = parseInt(String(s || "").replace(/[^\d]/g, ""), 10);
  return isNaN(n) ? 0 : n;
}

function formatMoneyKRW(num) {
  const n = Number(num);
  if (!Number.isFinite(n)) return "0원";
  return Math.round(n).toLocaleString("ko-KR") + "원";
}

export function formatDepositDisplay(num) {
  if (num == null || !Number.isFinite(num) || num < 0) return "0원";
  return num === 0 ? "0원" : num.toLocaleString("ko-KR") + "원";
}

export function buildWizardTotals(items, depositRaw) {
  let itemsTotal = 0;
  (items || []).forEach(function (item) {
    itemsTotal += parseAmount(item && item.price);
  });
  // 제품 가격 입력 전(itemsTotal=0)에는 예약금 상한이 없다. 0으로 clamp 하면
  // 최초 입력한 예약금이 통째로 사라진다(placeholder "0원"과 구분 불가).
  let deposit = parseAmount(depositRaw);
  if (itemsTotal > 0) {
    deposit = Math.min(deposit, itemsTotal);
  }
  const balance = Math.max(0, itemsTotal - deposit);
  return {
    items_total: itemsTotal,
    deposit_amount: deposit,
    balance_amount: balance,
  };
}

export function recalcWizardAmounts(root) {
  const items = collectProducts(root);
  const depositRaw = readValue(root.querySelector("#wiz-deposit-amount"));
  const totals = buildWizardTotals(items, depositRaw);
  const totalEl = root.querySelector("#foms-wizard-items-total");
  if (totalEl) {
    totalEl.textContent = formatMoneyKRW(totals.items_total);
  }
  const balanceRow = root.querySelector("#foms-wizard-balance-row");
  const balanceEl = root.querySelector("#foms-wizard-balance-amount");
  const showAmountRows = totals.items_total > 0;
  if (balanceRow) {
    balanceRow.hidden = !showAmountRows;
  }
  if (balanceEl) {
    balanceEl.textContent = formatMoneyKRW(totals.balance_amount);
  }
  return totals;
}

function bindWizardAmountInput(inputEl, root, scheduleSave, onRecalc) {
  if (!inputEl || inputEl.dataset.fomsWizardAmountBound === "1") {
    return;
  }
  inputEl.dataset.fomsWizardAmountBound = "1";
  // caret 을 실제로 옮긴다. iOS Safari 는 값 재대입 직후 caret 을 끝으로 되돌리는 경우가
  // 있어(접미사 "원" 뒤로 밀림) 다음 프레임에 한 번 더 확인해 바로잡는다.
  function applyAmountCaret(el, pos) {
    if (!el || typeof el.setSelectionRange !== "function") return;
    try {
      el.setSelectionRange(pos, pos);
    } catch (_e) {
      return; /* 포커스 밖 — caret 복원 실패는 무해 */
    }
    if (typeof window.requestAnimationFrame !== "function") return;
    window.requestAnimationFrame(function () {
      if (document.activeElement !== el || el.selectionStart === pos) return;
      try {
        el.setSelectionRange(pos, pos);
      } catch (_e2) {
        /* 무해 */
      }
    });
  }
  function setAmountCaretBeforeSuffix(el) {
    if (!el || typeof el.setSelectionRange !== "function" || !String(el.value || "").endsWith("원")) return;
    applyAmountCaret(el, Math.max(0, String(el.value || "").length - 1));
  }
  // 재포맷 후 caret 을 "끝에서부터의 오프셋"으로 보존한다(중간 자릿수 수정 시 끝으로
  // 튀지 않게). 접미사 "원" 뒤로는 절대 두지 않는다.
  function restoreAmountCaret(el, prevValue, prevCaret, formatted) {
    const caret = prevCaret == null ? prevValue.length : prevCaret;
    const fromEnd = Math.max(1, prevValue.length - caret);
    applyAmountCaret(el, Math.max(0, formatted.length - fromEnd));
  }
  function deleteAmountDigitBeforeSuffix(el) {
    const value = String(el.value || "");
    const start = el.selectionStart;
    const end = el.selectionEnd;
    if (!value.endsWith("원") || start == null || end == null || start !== end || start !== value.length) {
      return false;
    }
    const raw = value.replace(/[^0-9]/g, "");
    if (!raw) return false;
    const nextRaw = raw.slice(0, -1);
    el.value = nextRaw ? formatDepositDisplay(parseInt(nextRaw, 10)) : "";
    setAmountCaretBeforeSuffix(el);
    if (onRecalc) onRecalc();
    return true;
  }
  inputEl.addEventListener("keydown", function (event) {
    if (event.key !== "Backspace") return;
    if (deleteAmountDigitBeforeSuffix(this)) event.preventDefault();
  });
  inputEl.addEventListener("beforeinput", function (event) {
    if (event.inputType !== "deleteContentBackward") return;
    if (deleteAmountDigitBeforeSuffix(this)) event.preventDefault();
  });
  inputEl.addEventListener("input", function () {
    const prevValue = String(this.value || "");
    const prevCaret = this.selectionStart;
    const raw = prevValue.replace(/[^0-9]/g, "");
    if (!raw) {
      this.value = "";
      if (onRecalc) onRecalc();
      if (scheduleSave) scheduleSave();
      return;
    }
    const num = parseInt(raw, 10);
    const formatted = formatDepositDisplay(num);
    this.value = formatted;
    restoreAmountCaret(this, prevValue, prevCaret, formatted);
    if (onRecalc) onRecalc();
    if (scheduleSave) scheduleSave();
  });
}

export function bindWizardDepositInput(root, scheduleSave) {
  const depositEl = root.querySelector("#wiz-deposit-amount");
  if (!depositEl) {
    return;
  }
  bindWizardAmountInput(depositEl, root, scheduleSave, function () {
    recalcWizardAmounts(root);
  });
  if (depositEl.dataset.fomsWizardDepositBlurBound === "1") {
    return;
  }
  depositEl.dataset.fomsWizardDepositBlurBound = "1";
  depositEl.addEventListener("blur", function () {
    const items = collectProducts(root);
    let itemsTotal = 0;
    items.forEach(function (item) {
      itemsTotal += parseAmount(item && item.price);
    });
    let num = parseAmount(this.value);
    // 상한(출고가)이 아직 0이면 clamp 하지 않는다 — 최초 입력 시 값 증발 방지.
    if (itemsTotal > 0) {
      num = Math.min(num, itemsTotal);
    }
    this.value = num ? formatDepositDisplay(num) : "";
    recalcWizardAmounts(root);
  });
}

export function bindWizardPriceInputs(root, scheduleSave) {
  root.querySelectorAll('[data-product-field="price"]').forEach(function (priceEl) {
    bindWizardAmountInput(priceEl, root, scheduleSave, function () {
      recalcWizardAmounts(root);
    });
  });
}
