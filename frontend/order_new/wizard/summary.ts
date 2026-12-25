/** 마지막 단계의 요약을 그린다. */
import { buildWizardTotals, esc, parseAmount } from './amounts';
import { collectBasic, collectFlags, collectPayment, collectProducts, collectSchedule } from './collect';

function sumRow(dt, ddHtml) {
  return '<div class="foms-wizard__summary-row"><dt>' + esc(dt) + "</dt><dd>" + ddHtml + "</dd></div>";
}

function renderFlagsSummaryRow(root) {
  const flags = collectFlags(root);
  const chips = [];
  if (flags.regional_order) {
    let label = "지방주문";
    if (flags.regional_construction_type) {
      label += " · " + flags.regional_construction_type.replace(" 시공", "");
    }
    chips.push('<span class="foms-wizard__summary-flag">' + esc(label) + "</span>");
  }
  if (flags.factory2) {
    chips.push('<span class="foms-wizard__summary-flag">라홈시스템</span>');
  }
  if (flags.urgent) {
    chips.push('<span class="foms-wizard__summary-flag foms-wizard__summary-flag--urgent">긴급</span>');
  }
  if (!chips.length) {
    return "";
  }
  let body = '<span class="foms-wizard__summary-flags">' + chips.join("") + "</span>";
  if (flags.urgent && flags.urgent_reason) {
    body += '<div class="foms-wizard__summary-flag-reason">' + esc(flags.urgent_reason) + "</div>";
  }
  return sumRow("주문 구분", body);
}

export function renderSummary(root) {
  const basic = collectBasic(root);
  const schedule = collectSchedule(root);
  const items = collectProducts(root);

  const basicBody = root.querySelector("#foms-wizard-summary-basic-body");
  if (basicBody) {
    basicBody.innerHTML =
      sumRow("고객", esc(basic.customer_name) || "-") +
      sumRow("연락처", '<span class="foms-tabular">' + (esc(basic.phone) || "-") + "</span>") +
      sumRow("주소", esc(basic.address) || "-") +
      (basic.orderer ? sumRow("발주사", esc(basic.orderer)) : "");
  }

  let total = 0;
  const prodBody = root.querySelector("#foms-wizard-summary-products-body");
  if (prodBody) {
    prodBody.innerHTML = items
      .map(function (i, idx) {
        // 가로가 복합 표기(5700,4512,2300)일 수 있어 행 구분자로 ","를 쓰지 않는다.
        const dims = (i.spec_rows || [])
          .map(function (sp) {
            return [sp.spec_width, sp.spec_depth, sp.spec_height].filter(Boolean).join(" × ");
          })
          .filter(Boolean)
          .join(" / ");
        const amt = parseAmount(i.price);
        total += amt;
        return (
          '<div class="foms-wizard__summary-product">' +
          '<span class="foms-wizard__summary-product-name">' +
          (esc(i.product_name) || "(제품 " + (idx + 1) + ")") +
          "</span>" +
          (dims ? '<span class="foms-wizard__summary-product-spec foms-tabular">' + esc(dims) + "</span>" : "") +
          (amt ? '<span class="foms-wizard__summary-product-amt foms-tabular">' + amt.toLocaleString("ko-KR") + "원</span>" : "") +
          "</div>"
        );
      })
      .join("");
  }

  const payment = collectPayment(root);
  const totals = buildWizardTotals(items, payment.deposit);

  const totalEl = root.querySelector("#foms-wizard-summary-total");
  if (totalEl) {
    totalEl.textContent = totals.items_total.toLocaleString("ko-KR") + "원";
  }
  const depositRow = root.querySelector("#foms-wizard-summary-deposit-row");
  const depositEl = root.querySelector("#foms-wizard-summary-deposit");
  if (depositRow && depositEl) {
    if (totals.deposit_amount > 0) {
      depositRow.hidden = false;
      depositEl.textContent = totals.deposit_amount.toLocaleString("ko-KR") + "원";
    } else {
      depositRow.hidden = true;
      depositEl.textContent = "0원";
    }
  }
  const balanceRow = root.querySelector("#foms-wizard-summary-balance-row");
  const balanceEl = root.querySelector("#foms-wizard-summary-balance");
  if (balanceRow && balanceEl) {
    if (totals.items_total > 0) {
      balanceRow.hidden = false;
      balanceEl.textContent = totals.balance_amount.toLocaleString("ko-KR") + "원";
    } else {
      balanceRow.hidden = true;
      balanceEl.textContent = "0원";
    }
  }

  const schedBody = root.querySelector("#foms-wizard-summary-schedule-body");
  if (schedBody) {
    const meas = [schedule.measurement_date, schedule.measurement_time].filter(Boolean).join(" ");
    const cons = [schedule.construction_date, schedule.construction_time].filter(Boolean).join(" ");
    schedBody.innerHTML =
      sumRow("실측", '<span class="foms-tabular">' + (esc(meas) || "-") + "</span>") +
      sumRow("시공", '<span class="foms-tabular">' + (esc(cons) || "-") + "</span>") +
      (schedule.load_date ? sumRow("상차", '<span class="foms-tabular">' + esc(schedule.load_date) + "</span>") : "") +
      (schedule.sales_manager ? sumRow("영업", esc(schedule.sales_manager)) : "") +
      (schedule.construction_manager ? sumRow("시공담당", esc(schedule.construction_manager)) : "") +
      (schedule.notes ? sumRow("비고", esc(schedule.notes)) : "") +
      renderFlagsSummaryRow(root);
  }
}
