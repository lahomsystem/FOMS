/** 주문 마법사의 제품 카드를 접고 편다. */
import { formatPriceSummaryDisplay, readValue, sizeText } from './summary';

// 카드 순번은 화면 요소의 속성을 따른다. 카드를 지우거나 복제하면 마법사 스크립트가 다시 매긴다.
function wizardCardNumber(row: Element): number {
  const idx = parseInt(row.getAttribute("data-product-index") || "0", 10);
  return (isNaN(idx) ? 0 : idx) + 1;
}

/** 접힘 모양을 맞추고, 펼침 표시 요소를 돌려준다. */
function showFold(row: Element, head: Element | null, collapsed: boolean): Element | null {
  row.classList.toggle("foms-product-item--collapsed", collapsed);
  if (head) {
    head.setAttribute("aria-expanded", collapsed ? "false" : "true");
  }
  const expand = row.querySelector(".foms-product-item__expand");
  if (expand) {
    expand.textContent = collapsed ? "▾" : "▴";
  }
  return expand;
}

function toggleWizardRow(row: Element, collapsed: boolean): void {
  const head = row.querySelector("[data-foms-product-toggle], .foms-product-item__head");
  const expand = showFold(row, head, collapsed);
  if (expand) {
    expand.setAttribute("aria-label", collapsed ? "펼치기" : "접기");
  }
  const summary = row.querySelector("[data-foms-product-summary]");
  if (summary) {
    summary.textContent = buildWizardSummary(row);
  }
}

function bindCardHead(row: Element, head: Element): void {
  head.addEventListener("click", (ev) => {
    // 삭제 단추는 접고 펴지 않는다. 삭제는 마법사 스크립트가 맡는다.
    const target = ev.target as Element;
    if (target.closest && target.closest("[data-foms-product-remove]")) {
      return;
    }
    toggleWizardRow(row, !row.classList.contains("foms-product-item--collapsed"));
  });
}

function bindCardInputs(row: Element, summary: Element | null): void {
  row.querySelectorAll<HTMLInputElement>("[data-product-field]").forEach((input) => {
    input.addEventListener("input", () => {
      const titleEl = row.querySelector("[data-foms-product-title]");
      if (titleEl && input.getAttribute("data-product-field") === "product_name") {
        titleEl.textContent = readValue(input) || "제품 " + wizardCardNumber(row);
      }
      if (summary) {
        summary.textContent = buildWizardSummary(row);
      }
    });
  });
}

function startCard(row: HTMLElement, idx: number): void {
  if (row.dataset.fomsWizardProductBound === "1") {
    return;
  }
  row.dataset.fomsWizardProductBound = "1";
  const head = row.querySelector("[data-foms-product-toggle]");
  showFold(row, head, idx > 0);
  const summary = row.querySelector("[data-foms-product-summary]");
  if (summary) {
    summary.textContent = readValue(row.querySelector<HTMLInputElement>('[data-product-field="product_name"]')) || "제품명을 입력하세요";
  }
  if (head) bindCardHead(row, head);
  bindCardInputs(row, summary);
}

export function initWizardProducts(root?: ParentNode | null): void {
  const scope = root || document;
  scope.querySelectorAll<HTMLElement>(".foms-wizard__product-card[data-product-index]").forEach(startCard);
}

function buildWizardSummary(row: Element): string {
  // 가로 칸에 5700,4512,2300 처럼 여러 값을 적을 수 있어, 규격 줄 사이는 "," 가 아니라 " / " 로 잇는다.
  const dims = Array.from(row.querySelectorAll("[data-spec-row]"), (specRow) => sizeText(specRow, 'data-product-field'))
    .filter(Boolean)
    .join(" / ");
  const chunks: string[] = [];
  if (dims) chunks.push(dims);
  const priceDisplay = formatPriceSummaryDisplay(row.querySelector<HTMLInputElement>('[data-product-field="price"]'));
  if (priceDisplay) chunks.push(priceDisplay);
  return chunks.join(" · ") || readValue(row.querySelector<HTMLInputElement>('[data-product-field="product_name"]')) || "제품명 미입력";
}
