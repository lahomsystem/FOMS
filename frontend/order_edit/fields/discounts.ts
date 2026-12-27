/** 할인 줄을 더하고 합계를 맞춘다. */
import { offer } from '../../shell/hub';

interface Row {
  label: string;
  amount: number;
  /** 입력 중인 덧셈 · 뺄셈 식. 칸을 벗어나면 비운다. */
  expr?: string;
}

/** 서버에서 온 줄 하나. */
interface SavedRow {
  label?: unknown;
  amount?: unknown;
  expr?: unknown;
}

type AmountPage = Window & {
  erpCoerceAmount?: (value: unknown) => number;
  erpFormatDepositDisplay?: (amount: number) => string;
  erpCalculateRemaining?: () => void;
};

const DEFAULT_LABEL = "할인";
const MAX_ROWS = 20;
let rows: Row[] = [];

function coerce(value: unknown): number {
  const page = window as AmountPage;
  if (typeof page.erpCoerceAmount === "function") return page.erpCoerceAmount(value);
  const n = parseInt(String(value == null ? "" : value).replace(/[^0-9]/g, ""), 10);
  return Number.isFinite(n) && n > 0 ? n : 0;
}

function formatWon(n: number): string {
  const page = window as AmountPage;
  if (typeof page.erpFormatDepositDisplay === "function") return page.erpFormatDepositDisplay(n);
  return n > 0 ? n.toLocaleString("ko-KR") + "원" : "0원";
}

function totalOf(list: Row[]): number {
  return list.reduce(function (sum, row) { return sum + coerce(row.amount); }, 0);
}

function syncTotal(): void {
  const sum = totalOf(rows);
  const hidden = document.getElementById("erp-discount-amount") as HTMLInputElement | null;
  if (hidden) hidden.value = formatWon(sum);
  const sumEl = document.getElementById("erp-discount-sum");
  if (sumEl) {
    // 합계는 두 줄 이상일 때만 — 한 줄이면 그 줄 금액이 곧 합계다.
    sumEl.textContent = "합계 −" + formatWon(sum);
    sumEl.hidden = rows.length < 2 || sum <= 0;
  }
  const page = window as AmountPage;
  if (typeof page.erpCalculateRemaining === "function") page.erpCalculateRemaining();
}

/** "50000-10000" → 50,000-10,000 처럼 숫자마다 쉼표를 찍는다. 연산자가 없으면 null. */
function formatExpr(raw: string): string | null {
  if (!/[0-9][+-]/.test(raw)) return null;
  return raw.replace(/[0-9]+/g, function (d) { return parseInt(d, 10).toLocaleString("ko-KR"); });
}

/** 덧셈·뺄셈 식 결과(0 이상). 서버 eval_discount_expr 와 같은 규칙. */
function evalExpr(text: string): number {
  const body = String(text || "").replace(/[^0-9+-]/g, "");
  let total = 0;
  const re = /([+-]?)([0-9]+)/g;
  let m;
  while ((m = re.exec(body)) !== null) {
    // 식에 걸린 자리에는 숫자 묶음이 늘 있다.
    const n = parseInt(m[2]!, 10);
    total += m[1] === "-" ? -n : n;
  }
  return Math.max(0, total);
}

/** 할인 금액 칸: 입력 중엔 "50,000-10,000" 식을 받고, 칸을 벗어나면 결과 "40,000원"만 남긴다. */
function bindExprInput(el: HTMLInputElement, row: Row): void {
  function apply(raw: string): void {
    const expr = formatExpr(raw);
    if (expr) {
      el.value = expr;
      row.expr = expr;
      row.amount = evalExpr(raw);
    } else {
      const digits = raw.replace(/[^0-9]/g, "");
      el.value = digits ? formatWon(parseInt(digits, 10)) : "";
      row.expr = "";
      row.amount = coerce(digits);
      if (digits && typeof el.setSelectionRange === "function") {
        try { el.setSelectionRange(el.value.length - 1, el.value.length - 1); } catch (_e) { /* 포커스 밖 */ }
      }
    }
    syncTotal();
  }
  el.addEventListener("keydown", function (event) {
    if (event.key !== "Backspace") return;
    const v = String(el.value || "");
    // 글자 칸이라 커서 자리는 늘 숫자다.
    if (!v.endsWith("원") || el.selectionStart !== el.selectionEnd || el.selectionStart! < v.length - 1) return;
    event.preventDefault();
    const digits = v.replace(/[^0-9]/g, "");
    apply(digits.slice(0, -1));
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
  // 칸을 벗어나면 식 대신 최종 금액만 보여 준다(저장도 금액만).
  el.addEventListener("change", function () {
    row.amount = coerce(row.amount);
    row.expr = "";
    el.value = row.amount > 0 ? formatWon(row.amount) : "";
    syncTotal();
  });
  el.addEventListener("input", function (event) {
    if (event.isTrusted === false) return;
    apply(String(el.value || "").replace(/[^0-9+-]/g, ""));
  });
}

function buildRow(row: Row, index: number): HTMLDivElement {
  const wrap = document.createElement("div");
  wrap.className = "erp-discount-row";

  const label = document.createElement("input");
  label.type = "text";
  label.className = "erp-discount-row__label";
  label.maxLength = 64;
  label.placeholder = "할인 이름";
  label.value = row.label || "";
  label.setAttribute("aria-label", "할인 이름");
  label.addEventListener("input", function () { row.label = label.value; });

  const amount = document.createElement("input");
  amount.type = "text";
  amount.inputMode = "numeric";
  amount.maxLength = 24;
  amount.placeholder = "0원";
  amount.className = "erp-amount-value erp-amount-value--discount erp-discount-row__amount";
  amount.value = row.amount > 0 ? formatWon(row.amount) : "";
  amount.setAttribute("aria-label", "할인 금액");
  bindExprInput(amount, row);

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "erp-discount-row__remove";
  remove.textContent = "×";
  remove.title = "이 할인 지우기";
  remove.setAttribute("aria-label", "이 할인 지우기");
  remove.addEventListener("click", function () {
    rows.splice(index, 1);
    render();
    // 저절로 저장은 폼의 input 이벤트로 바뀐 것을 안다.
    const hidden = document.getElementById("erp-discount-amount");
    if (hidden) hidden.dispatchEvent(new Event("input", { bubbles: true }));
  });

  wrap.appendChild(label);
  wrap.appendChild(amount);
  wrap.appendChild(remove);
  return wrap;
}

function render(): void {
  const list = document.getElementById("erp-discount-list");
  if (list) {
    list.textContent = "";
    rows.forEach(function (row, i) { list.appendChild(buildRow(row, i)); });
  }
  const add = document.getElementById("erp-discount-add");
  if (add) add.hidden = rows.length >= MAX_ROWS;
  syncTotal();
}

/** 저장할 목록. 금액이 0 인 줄은 뺀다(서버도 다시 정리한다). */
function getItems(): Row[] {
  return rows
    .map(function (row) {
      const item: Row = { label: String(row.label || "").trim() || DEFAULT_LABEL, amount: coerce(row.amount) };
      if (row.expr) item.expr = row.expr;
      return item;
    })
    .filter(function (row) { return row.amount > 0; });
}

/**
 * 서버 값으로 줄을 채운다.
 * @param items payment.discounts
 * @param legacyAmount payment.discount (목록이 없을 때 한 줄로 보여 준다)
 */
function setItems(items: unknown, legacyAmount?: unknown): void {
  if (Array.isArray(items)) {
    rows = (items as SavedRow[])
      .filter(function (row) { return row && typeof row === "object"; })
      .map(function (row) {
        const expr = typeof row.expr === "string" ? row.expr : "";
        return { label: String(row.label || ""), amount: coerce(row.amount), expr: expr };
      })
      .filter(function (row) { return row.amount > 0; });
  } else {
    const legacy = coerce(legacyAmount);
    rows = legacy > 0 ? [{ label: DEFAULT_LABEL, amount: legacy }] : [];
  }
  render();
}

function bindAddButton(): void {
  const add = document.getElementById("erp-discount-add");
  if (!add || add.dataset.erpDiscountBound === "1") return;
  add.dataset.erpDiscountBound = "1";
  add.addEventListener("click", function () {
    if (rows.length >= MAX_ROWS) return;
    rows.push({ label: "", amount: 0 });
    render();
    const inputs = document.querySelectorAll<HTMLInputElement>("#erp-discount-list .erp-discount-row__label");
    if (inputs.length) inputs[inputs.length - 1]!.focus();
  });
}

export function startDiscountItems(): void {
  // 화면이 갈아 끼워지면 빈 목록에서 다시 시작한다. 앞 주문의 할인 줄이 다음 주문에 남으면 안 된다.
  rows = [];
  offer('erpGetDiscountItems', getItems, { forOldScripts: true });
  offer('erpSetDiscountItems', setItems, { forOldScripts: true });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindAddButton); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    bindAddButton();
  }
}
