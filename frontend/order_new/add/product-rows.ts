/** 제품 줄을 접고 펴는 단추와 저장 표시를 붙인다. */
import { html, setHtml } from '../../shell/html';
import { offer } from '../../shell/hub';
import { buildSummary, productTitle } from './summary';
import { initWizardProducts } from './wizard-rows';

const SUMMARY_FIELDS = ["product_name", "spec", "spec_width", "spec_depth", "spec_height", "price"];

function ensureAutosave(row: Element): Element {
  let el = row.querySelector(".foms-product-item__autosave");
  if (el) return el;
  el = document.createElement("div");
  el.className = "foms-product-item__autosave";
  el.setAttribute("aria-live", "polite");
  setHtml(el, html`
    <span class="foms-product-item__autosave-dot"></span>
    <span class="foms-product-item__autosave-text">실측 변경 즉시 저장됨</span>`);
  row.appendChild(el);
  return el;
}

function ensureSummary(row: Element): Element {
  let el = row.querySelector(".foms-product-item__summary");
  if (el) return el;
  el = document.createElement("div");
  el.className = "foms-product-item__summary";
  row.appendChild(el);
  return el;
}

function toggleRow(row: Element, collapsed: boolean): void {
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

function flipRow(row: Element): void {
  toggleRow(row, !row.classList.contains("foms-product-item--collapsed"));
}

function wrapRowBodies(row: Element): void {
  row.querySelectorAll(
    ":scope > .row, :scope > .col-12, :scope > div:not(.foms-product-item__head):not(.foms-product-item__summary):not(.foms-product-item__autosave)"
  ).forEach(function (el) {
    el.classList.add("foms-product-item__body");
  });
}

function addIndexAndTitle(headBar: Element, removeBtn: Element | null): void {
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
}

function addExpandButton(headBar: Element, removeBtn: Element | null): void {
  if (headBar.querySelector(".foms-product-item__expand")) return;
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

function bindHead(headBar: HTMLElement, row: Element): void {
  if (headBar.dataset.fomsAccordionBound) return;
  headBar.dataset.fomsAccordionBound = "1";
  headBar.addEventListener("click", function (ev) {
    const target = ev.target as Element;
    if (target.closest(".erp-remove-item-btn")) return;
    if (target.closest(".foms-product-item__expand")) {
      ev.stopPropagation();
    }
    flipRow(row);
  });
  headBar.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    ev.preventDefault();
    flipRow(row);
  });
}

function enhanceHead(row: Element, idx: number): void {
  const headBar =
    row.querySelector<HTMLElement>(".foms-product-item__head") ||
    row.querySelector<HTMLElement>(".d-flex.justify-content-between");
  if (!headBar) return;

  headBar.classList.add("foms-product-item__head");
  headBar.setAttribute("role", "button");
  headBar.setAttribute("tabindex", "0");

  const removeBtn = headBar.querySelector(".erp-remove-item-btn");
  addIndexAndTitle(headBar, removeBtn);
  addExpandButton(headBar, removeBtn);
  bindHead(headBar, row);

  // 두 칸은 바로 위에서 없으면 만들었으니 늘 있다.
  row.querySelector(".foms-product-item__index")!.textContent = "항목 " + (idx + 1);
  row.querySelector(".foms-product-item__title")!.textContent = productTitle(row);
}

function enhanceRow(row: HTMLElement, idx: number, collapseDefault: boolean): void {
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

function enhanceAll(root?: ParentNode | null): void {
  const wrap = (root || document).querySelector("#erp-items");
  if (!wrap) return;
  const rows = wrap.querySelectorAll<HTMLElement>(".erp-item-row");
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

/** 고친 칸에 따라 그 줄의 제목과 요약을 다시 쓴다. */
function showTyped(target: HTMLElement | null): void {
  if (!target || !target.dataset) return;
  const row = target.closest(".erp-item-row");
  if (!row) return;
  const field = target.dataset.erp;
  if (field === "product_name") {
    const titleEl = row.querySelector(".foms-product-item__title");
    if (titleEl) titleEl.textContent = productTitle(row);
  }
  if (field && SUMMARY_FIELDS.includes(field)) {
    ensureSummary(row).textContent = buildSummary(row);
  }
}

function bindTitleSync(root?: ParentNode | null): void {
  const wrap = (root || document).querySelector<HTMLElement>("#erp-items");
  if (!wrap || wrap.dataset.fomsProductItemBound) return;
  wrap.dataset.fomsProductItemBound = "1";
  wrap.addEventListener("input", function (ev) {
    showTyped(ev.target as HTMLElement | null);
  });
}

function showAutosave(row: Element | null | undefined): void {
  if (!row) return;
  ensureAutosave(row).classList.add("is-visible");
  window.setTimeout(function () {
    const autosave = row.querySelector(".foms-product-item__autosave");
    if (autosave) autosave.classList.remove("is-visible");
  }, 2200);
}

function init(root?: ParentNode | null): void {
  const scope = root || document;
  enhanceAll(scope);
  bindTitleSync(scope);
  const wrap = scope.querySelector<HTMLElement>("#erp-items");
  if (wrap && window.MutationObserver && !wrap.dataset.fomsProductItemObserver) {
    wrap.dataset.fomsProductItemObserver = "1";
    new MutationObserver(function () {
      enhanceAll(scope);
    }).observe(wrap, { childList: true, subtree: false });
  }
}

function listenOnDocument(): void {
  document.addEventListener("foms-inline-saved", function (ev) { // perf-ok: 문서를 새로 여는 화면이거나, 옆 창(fragment-loader)이 같은 파일을 한 번만 싣는다
    const detail = (ev as CustomEvent<{ itemIndex?: number } | null>).detail || {};
    if (detail.itemIndex == null) return;
    const rows = document.querySelectorAll("#erp-items .erp-item-row");
    showAutosave(rows[detail.itemIndex]);
  });

  document.addEventListener("DOMContentLoaded", function () { // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
    initWizardProducts(document);
  });
  document.addEventListener("foms:wizard-product-added", function (ev) { // perf-ok: 문서를 새로 여는 화면이거나, 옆 창(fragment-loader)이 같은 파일을 한 번만 싣는다
    const row = (ev as CustomEvent<{ row?: Element } | null>).detail?.row;
    if (row) initWizardProducts(row.parentElement || document);
  });
}

let listening = false;

export function startProductItem(): void {
  offer('fomsProductItem', {
    enhance: enhanceAll,
    showAutosave: showAutosave,
    initWizardProducts: initWizardProducts,
    init: init,
  }, { forOldScripts: true });

  // 화면이 바뀌어 다시 불려도 문서 듣기는 한 번만 건다.
  if (listening) return;
  listening = true;
  listenOnDocument();
}
