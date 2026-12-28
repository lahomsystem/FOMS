/** 제품 카드에서 누르고 적는 것을 듣는다. 나중에 더한 카드도 듣게 카드를 담은 상자에서 듣는다. */
import { recalcWizardAmounts } from './amounts';
import { readValue } from './collect';
import type { Desk } from './desk';
import { clearAlpineErrors } from './fill';
import { cloneProductCard, findFirstEmptyProductCard, renumberProductCards, revealEmptyProductCard } from './product-cards';
import { addSpecRow, updateSpecDelVisibility, updateSpecWidthPreview } from './spec-rows';
import type { Field } from './types';

const CARD = "[data-product-index]";

/** 제품명이 비었다는 알림은 카드마다 따로 있지 않고 하나뿐이라, 모든 카드를 채웠을 때만 지운다. */
function clearErrorsIfAllNamed(root: Element): void {
  const { count, firstEmpty } = findFirstEmptyProductCard(root);
  if (count && !firstEmpty) clearAlpineErrors(root);
}

export function bindAddProduct({ root, draftKey, save }: Desk): void {
  root.querySelector("#foms-wizard-add-product")?.addEventListener("click", () => {
    const container = root.querySelector("#foms-wizard-products");
    if (!container) return;
    const card = cloneProductCard(container, draftKey, save);
    if (card) revealEmptyProductCard(card);
    save();
  });
}

export function bindProductTyping({ root }: Desk): void {
  root.querySelector("#foms-wizard-products")?.addEventListener("input", (event) => {
    const field = event.target as Field;
    const name = field.getAttribute("data-product-field");
    if (name === "spec_width") updateSpecWidthPreview(field);
    if (name === "price") recalcWizardAmounts(root);
    if (name === "product_name") clearErrorsIfAllNamed(root);
  });
}

function removeProduct({ root, save }: Desk, button: Element): void {
  const container = root.querySelector("#foms-wizard-products");
  const card = button.closest(CARD);
  if (!container || !card || container.querySelectorAll(CARD).length <= 1) return;
  const order = parseInt(card.getAttribute("data-product-index") || "0", 10) + 1;
  const label = readValue(card.querySelector<Field>('[data-product-field="product_name"]')) || `제품 ${order}`;
  if (!window.confirm(`${label} 항목을 삭제할까요?`)) return;
  card.remove();
  renumberProductCards(container);
  recalcWizardAmounts(root);
  clearErrorsIfAllNamed(root);
  save();
}

function addRow({ save }: Desk, button: Element): void {
  const card = button.closest(CARD);
  if (!card) return;
  addSpecRow(card)?.querySelector<HTMLElement>('[data-product-field="spec_width"]')?.focus();
  save();
}

function removeRow({ save }: Desk, button: Element): void {
  const card = button.closest(CARD);
  button.closest("[data-spec-row]")?.remove();
  if (card) updateSpecDelVisibility(card);
  save();
}

export function bindProductClicks(desk: Desk): void {
  desk.root.addEventListener("click", (event) => {
    const target = event.target as Element;
    const removeButton = target.closest("[data-foms-product-remove]");
    if (removeButton) {
      event.preventDefault();
      event.stopPropagation();
      removeProduct(desk, removeButton);
      return;
    }
    const addButton = target.closest("[data-spec-add]");
    if (addButton) {
      addRow(desk, addButton);
      return;
    }
    const delButton = target.closest("[data-spec-del]");
    if (delButton) removeRow(desk, delButton);
  });
}
