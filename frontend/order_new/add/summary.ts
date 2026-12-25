/** 제품 줄을 접었을 때 보이는 요약 글. */

export function productTitle(row) {
  const nameEl = row.querySelector('[data-erp="product_name"]');
  const name = nameEl && nameEl.value ? String(nameEl.value).trim() : "";
  return name || "제품명 미입력";
}

export function formatPriceSummaryDisplay(priceEl) {
  if (!priceEl || !priceEl.value) return "";
  const raw = String(priceEl.value).trim();
  if (raw.endsWith("원")) return raw;
  const digits = raw.replace(/[^0-9]/g, "");
  if (!digits) return "";
  const n = parseInt(digits, 10);
  if (typeof window.erpFormatDepositDisplay === "function") {
    return window.erpFormatDepositDisplay(n);
  }
  return n.toLocaleString("ko-KR") + "원";
}

export function buildSummary(row) {
  const specs = [];
  const rawSpecEl = row.querySelector('[data-erp="spec"]');
  const rawSpec = rawSpecEl && rawSpecEl.value ? String(rawSpecEl.value).trim() : "";
  if (rawSpec) {
    specs.push(rawSpec.replace(/\s+/g, " "));
  } else {
    row.querySelectorAll(".erp-spec-row").forEach(function (specRow) {
      const w = specRow.querySelector('[data-erp="spec_width"]');
      const d = specRow.querySelector('[data-erp="spec_depth"]');
      const h = specRow.querySelector('[data-erp="spec_height"]');
      const parts = [w, d, h]
        .map(function (el) {
          return el && el.value ? String(el.value).trim() : "";
        })
        .filter(Boolean);
      if (parts.length) specs.push(parts.join("×"));
    });
  }
  const priceEl = row.querySelector('[data-erp="price"]');
  const priceDisplay = formatPriceSummaryDisplay(priceEl);
  const chunks = [];
  if (specs.length) chunks.push(specs.join(" / "));
  if (priceDisplay) chunks.push(priceDisplay);
  return chunks.join(" · ") || productTitle(row);
}
