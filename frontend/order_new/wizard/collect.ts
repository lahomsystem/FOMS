/** 마법사의 칸에서 값을 모은다. */

export function readValue(el) {
  return (el && el.value ? el.value : "").trim();
}

export function collectBasic(root) {
  return {
    customer_name: readValue(root.querySelector("#wiz-customer-name")),
    phone: readValue(root.querySelector("#wiz-phone")),
    orderer: readValue(root.querySelector("#wiz-orderer")),
    address: readValue(root.querySelector("#wiz-address")),
    received_date: readValue(root.querySelector("#wiz-received-date")),
  };
}

export function collectSchedule(root) {
  return {
    measurement_date: readValue(root.querySelector("#wiz-measurement-date")),
    measurement_time: readValue(root.querySelector("#wiz-measurement-time")),
    construction_date: readValue(root.querySelector("#wiz-construction-date")),
    construction_time: readValue(root.querySelector("#wiz-construction-time")),
    sales_manager: readValue(root.querySelector("#wiz-sales-manager")),
    construction_manager: readValue(root.querySelector("#wiz-construction-manager")),
    // 상차일은 지방주문 전용 — 체크가 꺼지면 값이 남아도 전송하지 않는다.
    load_date: readChecked(root.querySelector("#wiz-flag-regional"))
      ? readValue(root.querySelector("#wiz-load-date"))
      : "",
    notes: readValue(root.querySelector("#wiz-notes")),
  };
}

export function collectPayment(root) {
  return {
    deposit: readValue(root.querySelector("#wiz-deposit-amount")),
  };
}

export function readChecked(el) {
  return !!(el && el.checked);
}

// 주문 구분 플래그: 지방주문(=Order.is_regional 컬럼)·라홈시스템/긴급(=structured_data.flags).
export function collectFlags(root) {
  const regional = readChecked(root.querySelector("#wiz-flag-regional"));
  const urgent = readChecked(root.querySelector("#wiz-flag-urgent"));
  return {
    regional_order: regional,
    regional_construction_type: regional
      ? readValue(root.querySelector("#wiz-regional-construction-type"))
      : "",
    factory2: readChecked(root.querySelector("#wiz-flag-factory2")),
    urgent: urgent,
    urgent_reason: urgent ? readValue(root.querySelector("#wiz-urgent-reason")) : "",
  };
}

// 가로(W)는 textarea 라 줄바꿈이 섞일 수 있다. 저장 전 공백 1칸으로 평탄화한다.
function readSpecWidth(el) {
  return readValue(el).replace(/\s+/g, " ");
}

export function collectProducts(root) {
  const cards = root.querySelectorAll("[data-product-index]");
  const items = [];
  const readAtt = window.FomsWizardAttachments && window.FomsWizardAttachments.readAttachments;
  cards.forEach(function (card) {
    let specRows = [];
    card.querySelectorAll("[data-spec-row]").forEach(function (sr) {
      specRows.push({
        spec_width: readSpecWidth(sr.querySelector('[data-product-field="spec_width"]')),
        spec_depth: readValue(sr.querySelector('[data-product-field="spec_depth"]')),
        spec_height: readValue(sr.querySelector('[data-product-field="spec_height"]')),
      });
    });
    if (!specRows.length) {
      specRows = [{ spec_width: "", spec_depth: "", spec_height: "" }];
    }
    items.push({
      product_name: readValue(card.querySelector('[data-product-field="product_name"]')),
      spec_rows: specRows,
      internal: readValue(card.querySelector('[data-product-field="internal"]')),
      color: readValue(card.querySelector('[data-product-field="color"]')),
      option_detail: readValue(card.querySelector('[data-product-field="option_detail"]')),
      handle: readValue(card.querySelector('[data-product-field="handle"]')),
      misc: readValue(card.querySelector('[data-product-field="misc"]')),
      price: readValue(card.querySelector('[data-product-field="price"]')),
      measurement_date: readValue(card.querySelector('[data-product-field="measurement_date"]')),
      construction_date: readValue(card.querySelector('[data-product-field="construction_date"]')),
      extra_input: readValue(card.querySelector('[data-product-field="extra_input"]')),
      attachments: readAtt ? readAtt(card) : [],
    });
  });
  return items;
}
