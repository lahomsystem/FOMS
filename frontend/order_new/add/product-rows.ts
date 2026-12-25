/** 제품 줄을 접고 펴는 단추와 저장 표시를 붙인다. */
import { offer } from '../../shell/hub';
import { buildSummary, productTitle } from './summary';
import { initWizardProducts } from './wizard-rows';

function ensureAutosave(row) {
  let el = row.querySelector(".foms-product-item__autosave");
  if (el) return el;
  el = document.createElement("div");
  el.className = "foms-product-item__autosave";
  el.setAttribute("aria-live", "polite");
  el.innerHTML =
    '<span class="foms-product-item__autosave-dot"></span>' +
    '<span class="foms-product-item__autosave-text">실측 변경 즉시 저장됨</span>';
  row.appendChild(el);
  return el;
}

function ensureSummary(row) {
  let el = row.querySelector(".foms-product-item__summary");
  if (el) return el;
  el = document.createElement("div");
  el.className = "foms-product-item__summary";
  row.appendChild(el);
  return el;
}

function toggleRow(row, collapsed) {
  row.classList.toggle("foms-product-item--collapsed", collapsed);
  const head = row.querySelector(".foms-product-item__head");
  if (head) {
    head.setAttribute("aria-expanded", collapsed ? "false" : "true");
  }
  const expand = row.querySelector(".foms-product-item__expand");
  if (expand) {
    expand.textContent = collapsed ? "⌄" : "⌃";
    expand.setAttribute("aria-label", collapsed ? "펼치기" : "접기");
  }
  ensureSummary(row).textContent = buildSummary(row);
}

function wrapRowBodies(row) {
  row.querySelectorAll(
    ":scope > .row, :scope > .col-12, :scope > div:not(.foms-product-item__head):not(.foms-product-item__summary):not(.foms-product-item__autosave)"
  ).forEach(function (el) {
    el.classList.add("foms-product-item__body");
  });
}

function enhanceHead(row, idx) {
  let headBar = row.querySelector(".foms-product-item__head");
  if (!headBar) {
    headBar = row.querySelector(".d-flex.justify-content-between");
  }
  if (!headBar) return;

  headBar.classList.add("foms-product-item__head");
  headBar.setAttribute("role", "button");
  headBar.setAttribute("tabindex", "0");

  const removeBtn = headBar.querySelector(".erp-remove-item-btn");
  const titleLegacy = headBar.querySelector(".erp-item-title");

  if (!headBar.querySelector(".foms-product-item__index")) {
    const indexEl = document.createElement("span");
    indexEl.className = "foms-product-item__index";
    headBar.insertBefore(indexEl, headBar.firstChild);
  }
  if (!headBar.querySelector(".foms-product-item__title")) {
    const titleEl = document.createElement("span");
    titleEl.className = "foms-product-item__title";
    if (titleLegacy) {
      titleLegacy.replaceWith(titleEl);
    } else {
      headBar.insertBefore(titleEl, removeBtn || null);
    }
  }
  if (!headBar.querySelector(".foms-product-item__expand")) {
    const expandBtn = document.createElement("button");
    expandBtn.type = "button";
    expandBtn.className = "foms-product-item__expand";
    expandBtn.textContent = "⌃";
    expandBtn.setAttribute("aria-label", "접기");
    if (removeBtn) {
      headBar.insertBefore(expandBtn, removeBtn);
    } else {
      headBar.appendChild(expandBtn);
    }
  }

  if (!headBar.dataset.fomsAccordionBound) {
    headBar.dataset.fomsAccordionBound = "1";
    headBar.addEventListener("click", function (ev) {
      if (ev.target.closest(".erp-remove-item-btn")) return;
      if (ev.target.closest(".foms-product-item__expand")) {
        ev.stopPropagation();
      }
      toggleRow(row, !row.classList.contains("foms-product-item--collapsed"));
    });
    headBar.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      toggleRow(row, !row.classList.contains("foms-product-item--collapsed"));
    });
  }

  row.querySelector(".foms-product-item__index").textContent = "항목 " + (idx + 1);
  row.querySelector(".foms-product-item__title").textContent = productTitle(row);
}

function enhanceRow(row, idx, collapseDefault) {
  if (!row.classList.contains("erp-item-row")) return;
  row.classList.add("foms-product-item");
  row.dataset.fomsProductItem = "1";
  row.dataset.itemIndex = String(idx);
  enhanceHead(row, idx);
  wrapRowBodies(row);
  ensureSummary(row);
  ensureAutosave(row);
  toggleRow(row, !!collapseDefault);
}

function enhanceAll(root) {
  const wrap = (root || document).querySelector("#erp-items");
  if (!wrap) return;
  const rows = wrap.querySelectorAll(".erp-item-row");
  rows.forEach(function (row, idx) {
    const collapsed = idx > 0;
    if (row.dataset.fomsProductItem === "1") {
      enhanceHead(row, idx);
      ensureSummary(row).textContent = buildSummary(row);
      return;
    }
    enhanceRow(row, idx, collapsed);
  });
}

function bindTitleSync(root) {
  const wrap = (root || document).querySelector("#erp-items");
  if (!wrap || wrap.dataset.fomsProductItemBound) return;
  wrap.dataset.fomsProductItemBound = "1";
  wrap.addEventListener("input", function (ev) {
    const target = ev.target;
    if (!target || !target.dataset) return;
    const row = target.closest(".erp-item-row");
    if (!row) return;
    if (target.dataset.erp === "product_name") {
      const titleEl = row.querySelector(".foms-product-item__title");
      if (titleEl) titleEl.textContent = productTitle(row);
    }
    if (
      target.dataset.erp === "product_name" ||
      target.dataset.erp === "spec" ||
      target.dataset.erp === "spec_width" ||
      target.dataset.erp === "spec_depth" ||
      target.dataset.erp === "spec_height" ||
      target.dataset.erp === "price"
    ) {
      ensureSummary(row).textContent = buildSummary(row);
    }
  });
}

function showAutosave(row) {
  if (!row) return;
  ensureAutosave(row).classList.add("is-visible");
  window.setTimeout(function () {
    const autosave = row.querySelector(".foms-product-item__autosave");
    if (autosave) autosave.classList.remove("is-visible");
  }, 2200);
}

function init(root) {
  root = root || document;
  enhanceAll(root);
  bindTitleSync(root);
  const wrap = root.querySelector("#erp-items");
  if (wrap && window.MutationObserver && !wrap.dataset.fomsProductItemObserver) {
    wrap.dataset.fomsProductItemObserver = "1";
    new MutationObserver(function () {
      enhanceAll(root);
    }).observe(wrap, { childList: true, subtree: false });
  }
}

export function startProductItem(): void {
  offer('fomsProductItem', {
    enhance: enhanceAll,
    showAutosave: showAutosave,
    initWizardProducts: initWizardProducts,
    init: init,
  }, { forOldScripts: true });

  document.addEventListener("foms-inline-saved", function (ev) {
    var detail = ev.detail || {};
    if (detail.itemIndex == null) return;
    var rows = document.querySelectorAll("#erp-items .erp-item-row");
    showAutosave(rows[detail.itemIndex]);
  });

  document.addEventListener("DOMContentLoaded", function () {
    initWizardProducts(document);
  });
  document.addEventListener("foms:wizard-product-added", function (ev) {
    var row = ev.detail && ev.detail.row;
    if (row) initWizardProducts(row.parentElement || document);
  });
}
