/** 주문서의 값을 저장할 꼴로 모은다. */

/**
 * edit: 사람이 이 폼에서 고치고 [저장]해야 남는 것만 추린다. 폼을 읽을 때 딸려 오는 나머지까지 견주면 열어 보기만
 * 하거나 PUSH 만 보내도 '고친 것'이 된다. 빼는 것:
 *  - 화면 사본에서 그대로 옮겨 싣는 키(PUSH 기록 · AS 기록 …). 그 가운데 사람이 고치는 시공 담당자와 견적서 손줄은 남긴다.
 *  - 단계 말고 workflow 에 딸린 기록
 *  - 입금 확인 · 잔금 결제수단: 누르는 순간 서버에 저장된다. 초안은 [저장]해야 남으니 그대로 둔다.
 *  - 품목마다 붙는 단가 묶음(pricing): 제품명 · 규격 · 옵션 · 금액 칸에서 계산한 값이라 고치면 그 칸에서 드러난다.
 *    읽을 때마다 시각(computed_at)이 새로 찍히고, 제품 목록이 늦게 오면 나중에 붙는다.
 */
function editedParts(sd) {
  const parts = Object.assign({}, sd);
  window.ERP_PRESERVED_TOP_LEVEL_KEYS.forEach(function (key) { delete parts[key]; });
  parts.workers = (sd.shipment || {}).construction_workers;
  parts.workflow = (sd.workflow || {}).stage;
  // 손줄은 값만 정한 차례로 견준다 — 서버를 다녀오면 칸 차례가 바뀌고, 견적서 탭은 열기만 해도 빈 목록을 만든다.
  parts.estimate_rows = hasEstimatePreviewContent(sd) ? sd.estimate_preview.manual_rows.map(function (row) {
    return [row.after_index, row.product_name, row.spec, row.color, row.quantity, row.amount, row.affects_total === true];
  }) : undefined;
  if (!window.erpIsDraftBackedOrder()) {
    parts.payment = Object.assign({}, sd.payment);
    Object.keys(parts.payment).forEach(function (key) {
      if (/_confirmed|^balance_method/.test(key)) delete parts.payment[key];
    });
  }
  parts.items = (sd.items || []).map(function (item) { return Object.assign({}, item, { pricing: undefined }); });
  return parts;
}

/** edit: 폼이 바뀌었는지 비교할 때 쓰는 문자열. 화면을 열 때마다 새로 짓는 표식(draft_token)은 뺀다. */
export function editCompareJson(payload) {
  const sd = payload && payload.structured_data;
  return JSON.stringify(Object.assign({}, payload, { draft_token: undefined, structured_data: sd ? editedParts(sd) : sd }));
}

/** 단가 묶음이 붙은 품목이 있나 — 제품 이름이 계산기 제품 목록과 같은 라홈 주문. */
export function hasItemPricing(payload) {
  const items = ((payload && payload.structured_data) || {}).items;
  return Array.isArray(items) && items.some(function (item) { return !!(item && item.pricing); });
}

export function draftToken() {
  if (typeof window.erpGetDraftRequestToken === "function") {
    return window.erpGetDraftRequestToken();
  }
  return "";
}

function getVal(id) {
  const el = document.getElementById(id);
  return el ? el.value || "" : "";
}

function getCheck(id) {
  const el = document.getElementById(id);
  return el ? !!el.checked : false;
}

function constructionType() {
  if (typeof window.erpGetRegionalConstructionType === "function") {
    try {
      return window.erpGetRegionalConstructionType() || "";
    } catch (e) {
      return "";
    }
  }
  return getVal("erp-regional-construction-type");
}

/** 현재 폼 상태를 자동저장 payload로 직렬화. */
export function collectPayload() {
  let structured = null;
  if (typeof window.erpCollectStructured === "function") {
    try {
      structured = window.erpCollectStructured();
    } catch (e) {
      structured = null;
    }
  }
  return {
    draft_token: draftToken(),
    structured_data: structured,
    received_date: getVal("erp-received-date"),
    received_time: getVal("erp-received-time"),
    notes: getVal("erp-notes"),
    is_self_measurement: getCheck("erp-self-measurement"),
    is_regional: getCheck("erp-regional-order"),
    construction_type: constructionType(),
    // 협력사 지방주문 상차일 — 바뀌면 미저장(dirty)으로 잡히고 로컬 복원에도 실린다.
    shipping_scheduled_date: getVal("erp-partner-load-date"),
  };
}

function autosaveCoerceAmount(value) {
  if (typeof window.erpCoerceAmount === "function") return window.erpCoerceAmount(value);
  if (value == null) return 0;
  if (typeof value === "object") return autosaveCoerceAmount(value.amount || value.raw || value.value || 0);
  if (typeof value === "number") return Number.isFinite(value) && value > 0 ? Math.round(value) : 0;
  const digits = String(value || "").replace(/[^0-9]/g, "");
  return digits ? parseInt(digits, 10) : 0;
}

function autosaveTextValue(value) {
  if (value == null) return "";
  if (typeof value === "object") return autosaveTextValue(value.value || value.raw || value.text || "");
  return String(value || "").trim();
}

function hasPaymentContent(sd) {
  const payment = sd && sd.payment && typeof sd.payment === "object" ? sd.payment : {};
  const legacy = sd && sd.payments && typeof sd.payments === "object" ? sd.payments : {};
  const totals = sd && sd.totals && typeof sd.totals === "object" ? sd.totals : {};
  if (autosaveCoerceAmount(payment.deposit || legacy.deposit || totals.deposit_amount) > 0) return true;
  if (autosaveCoerceAmount(payment.discount || totals.discount_amount) > 0) return true;
  if (autosaveTextValue(payment.free_input || legacy.free_input)) return true;
  if (autosaveTextValue(payment.cash_receipt || legacy.cash_receipt)) return true;
  if (autosaveTextValue(payment.balance_note)) return true;
  return false;
}

function hasEstimatePreviewContent(sd) {
  const preview = sd && sd.estimate_preview && typeof sd.estimate_preview === "object" ? sd.estimate_preview : {};
  const rows = Array.isArray(preview.manual_rows) ? preview.manual_rows : [];
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i] || {};
    const keys = ["product_name", "spec", "color", "quantity", "amount"];
    for (let k = 0; k < keys.length; k++) {
      if (String(row[keys[k]] || "").trim()) return true;
    }
  }
  return false;
}

/** 사람이 의미 있게 입력했는지(서버 draft 생성 가치 판단). 서버와 동일 기준. */
export function hasMeaningfulContent(payload) {
  if ((payload.notes || "").trim()) return true;
  const sd = payload.structured_data;
  if (!sd || typeof sd !== "object") return false;
  if (hasPaymentContent(sd) || hasEstimatePreviewContent(sd)) return true;
  const cust = (sd.parties && sd.parties.customer) || {};
  const name = (cust.name || "").trim();
  const phone = (cust.phone || "").trim();
  if (name && name !== "ERP Order") return true;
  if (phone && phone !== "000-0000-0000") return true;
  const site = sd.site || {};
  const addr = (site.address_full || site.address_main || "").trim();
  if (addr && addr !== "-") return true;
  const items = sd.items || [];
  for (let i = 0; i < items.length; i++) {
    const it = items[i] || {};
    // 사용자가 실제로 채우는 필드만 본다. color/handle/misc/option_detail/internal은
    // 기본값 "상담"이 들어 있어, 포함하면 빈 폼도 "내용 있음"으로 오판 → 빈 draft가
    // 기존 draft를 덮어써 데이터 유실(production bug). product_name/spec/price만 신호.
    const keys = ["product_name", "spec", "price"];
    for (let k = 0; k < keys.length; k++) {
      if (String(it[keys[k]] || "").trim()) return true;
    }
  }
  return false;
}

/** 두 값이 같은가. 품목의 단가 묶음(pricing)은 읽을 때마다 시각이 새로 찍혀서 빼고 본다. */
function sameValue(a, b) {
  function plain(value) { return JSON.stringify(value, function (key, one) { return key === "pricing" ? undefined : one; }); }
  return plain(a) === plain(b);
}

/** 답을 기다리는 글(mine)에서 쓰던 사람이 안 건드린 칸(before 와 같은 칸)을 방금 저장한 값(saved)으로 바꾼다. 둘 다 고친 칸은 clashes 에 담는다. */
export function takeSavedCells(mine, before, saved, clashes) {
  if (sameValue(mine, before)) return saved;
  if (![mine, before, saved].every(function (one) { return one && typeof one === "object" && !Array.isArray(one); })) {
    if (!sameValue(saved, before) && !sameValue(saved, mine)) clashes.push(mine);
    return mine;
  }
  const out = {};
  Object.keys(Object.assign({}, saved, mine)).forEach(function (key) {
    out[key] = takeSavedCells(mine[key], before[key], saved[key], clashes);
  });
  return out;
}
