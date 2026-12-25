/** 주문 마법사의 제품 카드를 접고 편다. */
import { formatPriceSummaryDisplay } from './summary';

// 마법사 카드 순번은 DOM 속성이 정본(삭제/복제 후 wizard.js가 다시 매긴다).
function wizardCardNumber(row) {
  const idx = parseInt(row.getAttribute("data-product-index") || "0", 10);
  return (isNaN(idx) ? 0 : idx) + 1;
}

function toggleWizardRow(row, collapsed) {
  row.classList.toggle("foms-product-item--collapsed", collapsed);
  const head = row.querySelector("[data-foms-product-toggle], .foms-product-item__head");
  if (head) {
    head.setAttribute("aria-expanded", collapsed ? "false" : "true");
  }
  const expand = row.querySelector(".foms-product-item__expand");
  if (expand) {
    expand.textContent = collapsed ? "▾" : "▴";
    expand.setAttribute("aria-label", collapsed ? "펼치기" : "접기");
  }
  const summary = row.querySelector("[data-foms-product-summary]");
  if (summary) {
    summary.textContent = buildWizardSummary(row);
  }
}

export function initWizardProducts(root) {
  const scope = root || document;
  scope.querySelectorAll(".foms-wizard__product-card[data-product-index]").forEach(function (row, idx) {
    if (row.dataset.fomsWizardProductBound === "1") {
      return;
    }
    row.dataset.fomsWizardProductBound = "1";
    const collapsed = idx > 0;
    row.classList.toggle("foms-product-item--collapsed", collapsed);
    const head = row.querySelector("[data-foms-product-toggle]");
    if (head) {
      head.setAttribute("aria-expanded", collapsed ? "false" : "true");
    }
    const expand = row.querySelector(".foms-product-item__expand");
    if (expand) {
      expand.textContent = collapsed ? "▾" : "▴";
    }
    const summary = row.querySelector("[data-foms-product-summary]");
    if (summary) {
      summary.textContent = readValue(row.querySelector('[data-product-field="product_name"]')) || "제품명을 입력하세요";
    }
    if (head) {
      head.addEventListener("click", function (ev) {
        // 삭제 버튼 클릭은 접기/펴기가 아니다(wizard.js 위임 핸들러가 처리).
        if (ev.target.closest && ev.target.closest("[data-foms-product-remove]")) {
          return;
        }
        toggleWizardRow(row, !row.classList.contains("foms-product-item--collapsed"));
      });
    }
    row.querySelectorAll("[data-product-field]").forEach(function (input) {
      input.addEventListener("input", function () {
        const titleEl = row.querySelector("[data-foms-product-title]");
        if (titleEl && input.getAttribute("data-product-field") === "product_name") {
          titleEl.textContent = readValue(input) || "제품 " + wizardCardNumber(row);
        }
        if (summary) {
          summary.textContent = buildWizardSummary(row);
        }
      });
    });
  });
}

function readValue(el) {
  return el && el.value ? String(el.value).trim() : "";
}

function buildWizardSummary(row) {
  // 가로(W)가 복합 표기(5700,4512,2300)일 수 있어 행 구분자로 ","를 쓰지 않고 " / " 를 쓴다.
  const dims = Array.prototype.map
    .call(row.querySelectorAll("[data-spec-row]"), function (specRow) {
      return ["spec_width", "spec_depth", "spec_height"]
        .map(function (field) {
          return readValue(specRow.querySelector('[data-product-field="' + field + '"]'));
        })
        .filter(Boolean)
        .join("×");
    })
    .filter(Boolean)
    .join(" / ");
  const chunks = [];
  if (dims) chunks.push(dims);
  const priceDisplay = formatPriceSummaryDisplay(row.querySelector('[data-product-field="price"]'));
  if (priceDisplay) chunks.push(priceDisplay);
  return chunks.join(" · ") || readValue(row.querySelector('[data-product-field="product_name"]')) || "제품명 미입력";
}
