/** 휴대폰 주문 상세의 제품 줄을 접고 편다. */

const PRODUCT_ROW = "[data-foms-product-item]";
const PRODUCT_TOGGLE = "[data-foms-product-toggle]";

let listening = false;

function toggleProduct(row: Element): void {
  const collapsed = row.classList.toggle("foms-product-item--collapsed");
  const head = row.querySelector(PRODUCT_TOGGLE);
  const expand = row.querySelector(".foms-product-item__expand");
  if (head) {
    head.setAttribute("aria-expanded", collapsed ? "false" : "true");
  }
  if (expand) {
    expand.textContent = collapsed ? "⌄" : "⌃";
    expand.setAttribute("aria-label", collapsed ? "펼치기" : "접기");
  }
}

function bindProductRow(row: HTMLElement): void {
  if (row.dataset.fomsMobileProductBound === "1") {
    return;
  }
  row.dataset.fomsMobileProductBound = "1";

  const head = row.querySelector(PRODUCT_TOGGLE);
  if (!head) {
    return;
  }

  head.addEventListener("click", function () {
    toggleProduct(row);
  });
  head.addEventListener("keydown", function (ev) {
    const key = (ev as KeyboardEvent).key;
    if (key === "Enter" || key === " ") {
      ev.preventDefault();
      toggleProduct(row);
    }
  });
}

function initMobileDetailProducts(root?: ParentNode | null): void {
  (root || document).querySelectorAll<HTMLElement>(PRODUCT_ROW).forEach(bindProductRow);
}

export function startMobileProducts(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
      initMobileDetailProducts(document);
    });
  } else {
    initMobileDetailProducts(document);
  }
  if (!listening) {
    listening = true;
    document.addEventListener("foms:main-content-swapped", function () { // perf-ok: 이 화면은 셸이 갈아 끼우지 않고 문서를 새로 연다. 그래서 한 번만 묶인다
      initMobileDetailProducts(document);
    });
  }
}
