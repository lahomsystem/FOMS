/** 마법사의 제품 카드를 늘리고 다시 센다. */
import { bindWizardPriceInputs, formatDepositDisplay, parseAmount } from './amounts';
import { readValue } from './collect';

// 카드 순번은 DOM 순서가 정본이다. 복제/삭제 후 인덱스·헤더 라벨·첨부 input id를
// 한 곳에서 다시 매긴다(복제본이 "#1 제품 1"로 고정되던 결함의 근본 수정).
export function renumberProductCards(container) {
  if (!container) {
    return;
  }
  const cards = container.querySelectorAll("[data-product-index]");
  const multi = cards.length > 1;
  Array.prototype.forEach.call(cards, function (card, idx) {
    card.setAttribute("data-product-index", String(idx));
    const indexEl = card.querySelector(".foms-product-item__index");
    if (indexEl) {
      indexEl.textContent = "#" + (idx + 1);
    }
    const titleEl = card.querySelector("[data-foms-product-title]");
    if (titleEl) {
      titleEl.textContent =
        readValue(card.querySelector('[data-product-field="product_name"]')) || "제품 " + (idx + 1);
    }
    const input = card.querySelector("[data-wizard-attachment-input]");
    if (input) {
      input.id = "wiz-attach-input-" + idx;
    }
    const widget = card.querySelector("[data-foms-photo-capture]");
    if (widget) {
      widget.setAttribute("data-target-input", "wiz-attach-input-" + idx);
    }
    const removeBtn = card.querySelector("[data-foms-product-remove]");
    if (removeBtn) {
      removeBtn.hidden = !multi;
    }
  });
}

export function cloneProductCard(container, draftKey, scheduleSave) {
  const cards = container.querySelectorAll("[data-product-index]");
  const template = cards[0];
  if (!template) {
    return null;
  }
  const clone = template.cloneNode(true);
  const nextIndex = cards.length;
  clone.setAttribute("data-product-index", String(nextIndex));
  clone.querySelectorAll("input, textarea").forEach(function (input) {
    input.value = "";
    input.removeAttribute("data-foms-wizard-amount-bound");
  });
  clone.querySelectorAll("[data-spec-w-preview]").forEach(function (pv) {
    pv.textContent = "";
    pv.classList.remove("is-invalid");
  });
  // 규격은 1행으로 리셋(템플릿이 다중 행 상태였을 수 있음).
  const specRowsWrap = clone.querySelector("[data-spec-rows]");
  if (specRowsWrap) {
    const srows = specRowsWrap.querySelectorAll("[data-spec-row]");
    for (let si = srows.length - 1; si >= 1; si -= 1) {
      srows[si].remove();
    }
  }
  // ERP 폼 방식: 내부/색상/옵션/손잡이/기타 신규 항목 기본값 '상담'.
  clone.querySelectorAll("[data-default-consult]").forEach(function (el) {
    el.value = "상담";
  });
  // 음성 입력 마이크는 첫 카드에서 바인딩된 것이라 복제되면 리스너가 없는 죽은 버튼이다.
  // 복제본의 마이크 버튼/바인딩 표식을 제거(래퍼는 재사용)하고 아래에서 새로 부착한다.
  clone.querySelectorAll(".foms-voice-btn").forEach(function (b) {
    b.remove();
  });
  clone.querySelectorAll("[data-foms-voice-bound]").forEach(function (el) {
    el.removeAttribute("data-foms-voice-bound");
  });
  updateSpecDelVisibility(clone);
  const input = clone.querySelector("[data-wizard-attachment-input]");
  if (input) {
    input.id = "wiz-attach-input-" + nextIndex;
  }
  const widget = clone.querySelector("[data-foms-photo-capture]");
  if (widget) {
    widget.setAttribute("data-target-input", "wiz-attach-input-" + nextIndex);
  }
  clone._wizardAttachmentsBound = false;
  container.appendChild(clone);
  renumberProductCards(container);
  if (window.FomsWizardAttachments) {
    window.FomsWizardAttachments.resetCard(clone);
    window.FomsWizardAttachments.bindCard(clone, draftKey, scheduleSave);
  }
  clone.dataset.fomsWizardProductBound = "";
  if (window.fomsProductItem && typeof window.fomsProductItem.initWizardProducts === "function") {
    window.fomsProductItem.initWizardProducts(container);
  }
  bindWizardPriceInputs(container, scheduleSave);
  if (window.FomsVoiceInput && typeof window.FomsVoiceInput.attachWizard === "function") {
    window.FomsVoiceInput.attachWizard(clone);
  }
  return clone;
}

/* ---- 규격 다중 행 (ERP 모바일 폼 방식) ---- */
export function updateSpecDelVisibility(card) {
  const rowsWrap = card.querySelector("[data-spec-rows]");
  if (!rowsWrap) return;
  const rows = rowsWrap.querySelectorAll("[data-spec-row]");
  rows.forEach(function (r) {
    const del = r.querySelector("[data-spec-del]");
    if (del) del.hidden = rows.length <= 1;
  });
}

/* ---- 가로(W) 복합 표기 합계 미리보기 ---- */
// 합계 규칙은 SSOT 를 그대로 부른다(static/js/wdcalculator/spec-width-eval.js
// · 파이썬 정본 foms/services/erp_template_filters.py eval_spec_width_mm).
// 마법사에서 같은 규칙을 다시 구현하지 않는다.
export function updateSpecWidthPreview(inputEl) {
  if (!inputEl || !inputEl.closest) return;
  const row = inputEl.closest("[data-spec-row]");
  const pv = row && row.querySelector("[data-spec-w-preview]");
  if (!pv) return;
  const raw = String(inputEl.value || "").trim();
  if (!raw || typeof window.evalSpecWidthMm !== "function") {
    pv.textContent = "";
    pv.classList.remove("is-invalid");
    return;
  }
  const mm = Math.round(window.evalSpecWidthMm(raw));
  if (!mm) {
    // 숫자를 하나도 못 읽었다. 칸이 자유 입력이 되면서 `57OO`(알파벳 O) 같은 오타가
    // 조용히 0mm 으로 저장될 수 있게 됐다 — 가로는 출고 W/300 계산에 쓰이므로 말해 준다.
    pv.textContent = "가로 표기를 확인하세요";
    pv.classList.add("is-invalid");
    return;
  }
  // 순수한 숫자만 적혔으면 합계를 되풀이하지 않는다(화면 소음).
  // 그 밖에는 **무엇이 적혔든** 읽어 낸 총합을 보인다 — SSOT 는 첫 숫자만 집어내므로
  // `57OO`(알파벳 O) 같은 오타가 경고 없이 57mm 이라는 그럴듯한 오답이 된다.
  // 총합을 보여 주면 사용자가 그 자리에서 알아챈다.
  if (/^[\d\s]+$/.test(raw)) {
    pv.textContent = "";
    pv.classList.remove("is-invalid");
    return;
  }
  pv.textContent = "총 " + mm.toLocaleString("ko-KR") + "mm";
  pv.classList.remove("is-invalid");
}

export function refreshSpecWidthPreviews(scope) {
  if (!scope || !scope.querySelectorAll) return;
  scope.querySelectorAll('[data-product-field="spec_width"]').forEach(updateSpecWidthPreview);
}

export function addSpecRow(card) {
  const rowsWrap = card.querySelector("[data-spec-rows]");
  if (!rowsWrap) return null;
  const first = rowsWrap.querySelector("[data-spec-row]");
  if (!first) return null;
  const clone = first.cloneNode(true);
  // 가로(W) 칸이 textarea 라 "input" 만 잡으면 앞 행 복합 폭이 그대로 복사된다.
  clone.querySelectorAll("input, textarea").forEach(function (i) {
    i.value = "";
  });
  clone.querySelectorAll("[data-spec-w-preview]").forEach(function (pv) {
    pv.textContent = "";
    pv.classList.remove("is-invalid");
  });
  // 규격칸도 음성 입력 대상이라 복제된 죽은 마이크를 제거하고 새 행에 재부착한다.
  clone.querySelectorAll(".foms-voice-btn").forEach(function (b) {
    b.remove();
  });
  clone.querySelectorAll("[data-foms-voice-bound]").forEach(function (el) {
    el.removeAttribute("data-foms-voice-bound");
  });
  rowsWrap.appendChild(clone);
  if (window.FomsVoiceInput && typeof window.FomsVoiceInput.attachWizard === "function") {
    window.FomsVoiceInput.attachWizard(clone);
  }
  updateSpecDelVisibility(card);
  return clone;
}

function setSpecRowCount(card, n) {
  const rowsWrap = card.querySelector("[data-spec-rows]");
  if (!rowsWrap) return;
  let rows = rowsWrap.querySelectorAll("[data-spec-row]");
  while (rows.length < n) {
    addSpecRow(card);
    rows = rowsWrap.querySelectorAll("[data-spec-row]");
  }
  while (rows.length > n && rows.length > 1) {
    rows[rows.length - 1].remove();
    rows = rowsWrap.querySelectorAll("[data-spec-row]");
  }
  updateSpecDelVisibility(card);
}

function fillProductCard(card, item) {
  if (!card || !item) {
    return;
  }
  const fields = [
    "product_name",
    "internal",
    "color",
    "option_detail",
    "handle",
    "misc",
    "price",
    "extra_input",
  ];
  fields.forEach(function (name) {
    const el = card.querySelector('[data-product-field="' + name + '"]');
    if (!el || item[name] == null || item[name] === "") {
      return;
    }
    if (name === "price") {
      const amt = parseAmount(item[name]);
      el.value = amt > 0 ? formatDepositDisplay(amt) : "";
      return;
    }
    el.value = item[name];
  });
  const specRows = item.spec_rows && item.spec_rows.length ? item.spec_rows : [{}];
  setSpecRowCount(card, specRows.length);
  const rowEls = card.querySelectorAll("[data-spec-row]");
  specRows.forEach(function (sr, i) {
    const rowEl = rowEls[i];
    if (!rowEl) return;
    ["spec_width", "spec_depth", "spec_height"].forEach(function (name) {
      const inp = rowEl.querySelector('[data-product-field="' + name + '"]');
      if (inp) inp.value = sr[name] != null ? sr[name] : "";
    });
  });
  refreshSpecWidthPreviews(card);
  if (window.FomsWizardAttachments) {
    window.FomsWizardAttachments.applyAttachments(card, item.attachments);
  }
}

export function expandWizardCard(card) {
  if (!card) return;
  card.classList.remove("foms-product-item--collapsed");
  const head = card.querySelector("[data-foms-product-toggle], .foms-product-item__head");
  if (head) head.setAttribute("aria-expanded", "true");
  const expand = card.querySelector(".foms-product-item__expand");
  if (expand) expand.textContent = "▴";
}

// 미입력 제품 카드가 접혀 있거나 화면 밖이면 사용자가 인지하지 못해
// "제품명을 입력했는데도 계속 입력하라고" 보인다. 실제 빈 카드를 펼쳐 노출·포커스한다.
export function revealEmptyProductCard(card) {
  expandWizardCard(card);
  const nameEl = card.querySelector('[data-product-field="product_name"]');
  if (!nameEl) return;
  try {
    nameEl.scrollIntoView({ block: "center", behavior: "smooth" });
  } catch (e) {
    nameEl.scrollIntoView();
  }
  window.setTimeout(function () {
    try {
      nameEl.focus({ preventScroll: true });
    } catch (e2) {
      nameEl.focus();
    }
  }, 50);
}

export function findFirstEmptyProductCard(root) {
  const container = root.querySelector("#foms-wizard-products");
  const cards = container ? container.querySelectorAll("[data-product-index]") : [];
  let firstEmpty = null;
  Array.prototype.forEach.call(cards, function (card) {
    if (firstEmpty) return;
    const nameEl = card.querySelector('[data-product-field="product_name"]');
    if (!nameEl || !readValue(nameEl)) {
      firstEmpty = card;
    }
  });
  return { count: cards.length, firstEmpty: firstEmpty };
}

export function applyProducts(root, items, draftKey, scheduleSave) {
  if (!items || !items.length) {
    return;
  }
  const container = root.querySelector("#foms-wizard-products");
  if (!container) {
    return;
  }
  while (container.querySelectorAll("[data-product-index]").length < items.length) {
    cloneProductCard(container, draftKey, scheduleSave);
  }
  items.forEach(function (item, idx) {
    const card = container.querySelector('[data-product-index="' + idx + '"]');
    fillProductCard(card, item);
  });
  renumberProductCards(container);
}
