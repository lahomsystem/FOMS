/** 제품 줄을 접었을 때 보이는 요약 글. */
import { ask } from '../../shell/hub';

export function readValue(el: HTMLInputElement | null): string {
  return el && el.value ? String(el.value).trim() : "";
}

/** 규격 한 줄의 가로 · 깊이 · 높이 칸을 `×` 로 잇는다. 칸을 찾는 속성 이름은 화면마다 다르다. */
export function sizeText(specRow: Element, attribute: 'data-erp' | 'data-product-field'): string {
  return ["spec_width", "spec_depth", "spec_height"]
    .map((field) => readValue(specRow.querySelector<HTMLInputElement>(`[${attribute}="${field}"]`)))
    .filter(Boolean)
    .join("×");
}

export function productTitle(row: Element): string {
  return readValue(row.querySelector<HTMLInputElement>('[data-erp="product_name"]')) || "제품명 미입력";
}

export function formatPriceSummaryDisplay(priceEl: HTMLInputElement | null): string {
  if (!priceEl || !priceEl.value) return "";
  const raw = String(priceEl.value).trim();
  if (raw.endsWith("원")) return raw;
  const digits = raw.replace(/[^0-9]/g, "");
  if (!digits) return "";
  const n = parseInt(digits, 10);
  // 주문 화면이 금액 꼴을 내놓았으면 그것을 쓴다.
  const format = ask<(amount: number) => string>('erpFormatDepositDisplay');
  if (typeof format === "function") return format(n);
  return n.toLocaleString("ko-KR") + "원";
}

/** 한 칸에 적은 규격이 있으면 그것만, 없으면 규격 줄마다 하나씩 모은다. */
function specTexts(row: Element): string[] {
  const rawSpec = readValue(row.querySelector<HTMLInputElement>('[data-erp="spec"]'));
  if (rawSpec) return [rawSpec.replace(/\s+/g, " ")];
  return Array.from(row.querySelectorAll(".erp-spec-row"), (specRow) => sizeText(specRow, 'data-erp')).filter(Boolean);
}

export function buildSummary(row: Element): string {
  const specs = specTexts(row);
  const priceDisplay = formatPriceSummaryDisplay(row.querySelector<HTMLInputElement>('[data-erp="price"]'));
  const chunks: string[] = [];
  if (specs.length) chunks.push(specs.join(" / "));
  if (priceDisplay) chunks.push(priceDisplay);
  return chunks.join(" · ") || productTitle(row);
}
