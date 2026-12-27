/** 마지막 단계의 요약을 그린다. */
import { buildWizardTotals, esc, parseAmount } from './amounts';
import { collectBasic, collectFlags, collectPayment, collectProducts, collectSchedule } from './collect';
import type { DraftFlags, DraftItem } from './types';

function sumRow(dt: string, ddHtml: string): string {
  return '<div class="foms-wizard__summary-row"><dt>' + esc(dt) + "</dt><dd>" + ddHtml + "</dd></div>";
}

/** 적은 값이 있을 때만 줄을 만든다. */
function filledRow(dt: string, value: string): string {
  return value ? sumRow(dt, esc(value)) : "";
}

function numberRow(dt: string, value: string): string {
  return sumRow(dt, '<span class="foms-tabular">' + (esc(value) || "-") + "</span>");
}

function won(amount: number): string {
  return amount.toLocaleString("ko-KR") + "원";
}

function setHtml(root: Element, selector: string, draw: () => string): void {
  const box = root.querySelector(selector);
  if (box) box.innerHTML = draw();
}

function regionalLabel(type: string): string {
  return type ? "지방주문 · " + type.replace(" 시공", "") : "지방주문";
}

function flagChips(flags: DraftFlags, factory2Label: string): string {
  const chips: string[] = [];
  if (flags.regional_order) {
    chips.push('<span class="foms-wizard__summary-flag">' + esc(regionalLabel(flags.regional_construction_type)) + "</span>");
  }
  if (flags.factory2) {
    chips.push('<span class="foms-wizard__summary-flag">' + esc(factory2Label) + "</span>");
  }
  if (flags.urgent) {
    chips.push('<span class="foms-wizard__summary-flag foms-wizard__summary-flag--urgent">긴급</span>');
  }
  return chips.join("");
}

function renderFlagsSummaryRow(root: Element): string {
  const flags = collectFlags(root);
  const chips = flagChips(flags, root.getAttribute("data-factory2-label") || "");
  if (!chips) return "";
  const reason = flags.urgent_reason
    ? '<div class="foms-wizard__summary-flag-reason">' + esc(flags.urgent_reason) + "</div>"
    : "";
  return sumRow("주문 구분", '<span class="foms-wizard__summary-flags">' + chips + "</span>" + reason);
}

function basicRows(root: Element): string {
  const basic = collectBasic(root);
  return (
    sumRow("고객", esc(basic.customer_name) || "-") +
    numberRow("연락처", basic.phone) +
    sumRow("주소", esc(basic.address) || "-") +
    filledRow("발주사", basic.orderer)
  );
}

/** 가로에 쉼표를 넣어 여러 값을 적기도 해서, 규격 줄은 쉼표 대신 빗금으로 나눈다. */
function specText(item: DraftItem): string {
  return item.spec_rows
    .map((row) => [row.spec_width, row.spec_depth, row.spec_height].filter(Boolean).join(" × "))
    .filter(Boolean)
    .join(" / ");
}

function productRow(item: DraftItem, at: number): string {
  const spec = specText(item);
  const amount = parseAmount(item.price);
  return (
    '<div class="foms-wizard__summary-product">' +
    '<span class="foms-wizard__summary-product-name">' +
    (esc(item.product_name) || "(제품 " + (at + 1) + ")") +
    "</span>" +
    (spec ? '<span class="foms-wizard__summary-product-spec foms-tabular">' + esc(spec) + "</span>" : "") +
    (amount ? '<span class="foms-wizard__summary-product-amt foms-tabular">' + won(amount) + "</span>" : "") +
    "</div>"
  );
}

/** 줄과 금액 칸이 둘 다 있을 때만 바꾼다. */
function showAmountRow(root: Element, name: string, shown: boolean, amount: number): void {
  const row = root.querySelector<HTMLElement>(`#foms-wizard-summary-${name}-row`);
  const value = root.querySelector(`#foms-wizard-summary-${name}`);
  if (!row || !value) return;
  row.hidden = !shown;
  value.textContent = shown ? won(amount) : "0원";
}

function renderAmounts(root: Element, items: DraftItem[]): void {
  const totals = buildWizardTotals(items, collectPayment(root).deposit);
  const totalEl = root.querySelector("#foms-wizard-summary-total");
  if (totalEl) totalEl.textContent = won(totals.items_total);
  showAmountRow(root, "deposit", totals.deposit_amount > 0, totals.deposit_amount);
  showAmountRow(root, "balance", totals.items_total > 0, totals.balance_amount);
}

function scheduleRows(root: Element): string {
  const schedule = collectSchedule(root);
  const measured = [schedule.measurement_date, schedule.measurement_time].filter(Boolean).join(" ");
  const built = [schedule.construction_date, schedule.construction_time].filter(Boolean).join(" ");
  return (
    numberRow("실측", measured) +
    numberRow("시공", built) +
    (schedule.load_date ? numberRow("상차", schedule.load_date) : "") +
    filledRow("영업", schedule.sales_manager) +
    filledRow("시공담당", schedule.construction_manager) +
    filledRow("비고", schedule.notes) +
    renderFlagsSummaryRow(root)
  );
}

export function renderSummary(root: Element): void {
  const items = collectProducts(root);
  setHtml(root, "#foms-wizard-summary-basic-body", () => basicRows(root));
  setHtml(root, "#foms-wizard-summary-products-body", () => items.map(productRow).join(""));
  renderAmounts(root, items);
  setHtml(root, "#foms-wizard-summary-schedule-body", () => scheduleRows(root));
}
