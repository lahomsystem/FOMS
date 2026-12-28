/** 마법사의 제품 카드를 늘리고 다시 센다. */
import { ask } from '../../shell/hub';
import { bindWizardPriceInputs, formatDepositDisplay, parseAmount } from './amounts';
import { readValue } from './collect';
import { attachVoice, clearCopy, refreshSpecWidthPreviews, setSpecRowCount, trimSpecRows } from './spec-rows';
import type { Field, SaveDraft, SavedItem } from './types';

const CARD = "[data-product-index]";
const PRODUCT_NAME = '[data-product-field="product_name"]';
const PLAIN_FIELDS = ["product_name", "internal", "color", "option_detail", "handle", "misc", "price", "extra_input"] as const;
const SPEC_FIELDS = ["spec_width", "spec_depth", "spec_height"] as const;

/** 첨부 스크립트가 내놓은 것 가운데 카드가 쓰는 것. */
interface CardAttachments {
  resetCard: (card: Element) => void;
  bindCard: (card: Element, draftKey: string, scheduleSave: SaveDraft) => void;
  applyAttachments: (card: Element, attachments: SavedItem['attachments']) => void;
}

/** 제품 줄 스크립트가 내놓은 것 가운데 마법사가 쓰는 것. */
interface ProductItem {
  initWizardProducts?: (scope: Element) => void;
}

/** 새로 생긴 카드에 접고 펴기를 단다. */
export function bindProductToggles(scope: Element): void {
  ask<ProductItem>('fomsProductItem')?.initWizardProducts?.(scope);
}

function renumberCard(card: Element, index: number, removable: boolean): void {
  const inputId = `wiz-attach-input-${index}`;
  card.setAttribute("data-product-index", String(index));
  const indexEl = card.querySelector(".foms-product-item__index");
  if (indexEl) indexEl.textContent = `#${index + 1}`;
  const titleEl = card.querySelector("[data-foms-product-title]");
  if (titleEl) titleEl.textContent = readValue(card.querySelector<Field>(PRODUCT_NAME)) || `제품 ${index + 1}`;
  const input = card.querySelector("[data-wizard-attachment-input]");
  if (input) input.id = inputId;
  card.querySelector("[data-foms-photo-capture]")?.setAttribute("data-target-input", inputId);
  const removeBtn = card.querySelector<HTMLElement>("[data-foms-product-remove]");
  if (removeBtn) removeBtn.hidden = !removable;
}

/** 카드를 놓인 차례대로 다시 센다. 더하거나 지운 뒤에 번호 · 제목 · 첨부 칸 이름을 여기서 한 번에 맞춘다. */
export function renumberProductCards(container: Element | null): void {
  const cards = container?.querySelectorAll(CARD) ?? [];
  cards.forEach((card, index) => renumberCard(card, index, cards.length > 1));
}

/** 첫 카드를 베껴 새 제품의 처음 모습으로 되돌린다. */
function copyCard(template: Element): HTMLElement {
  const copy = template.cloneNode(true) as HTMLElement;
  clearCopy(copy);
  copy.querySelectorAll("[data-foms-wizard-amount-bound]").forEach((el) => el.removeAttribute("data-foms-wizard-amount-bound"));
  copy.querySelectorAll<Field>("[data-default-consult]").forEach((el) => { el.value = "상담"; });
  trimSpecRows(copy, 1);
  return copy;
}

export function cloneProductCard(container: Element, draftKey: string, scheduleSave: SaveDraft): HTMLElement | null {
  const template = container.querySelector(CARD);
  if (!template) return null;
  const card = copyCard(template);
  container.appendChild(card);
  renumberProductCards(container);
  const attachments = ask<CardAttachments>('FomsWizardAttachments');
  attachments?.resetCard(card);
  attachments?.bindCard(card, draftKey, scheduleSave);
  card.dataset.fomsWizardProductBound = "";
  bindProductToggles(container);
  bindWizardPriceInputs(container, scheduleSave);
  attachVoice(card);
  return card;
}

function fillPlainFields(card: Element, item: SavedItem): void {
  for (const name of PLAIN_FIELDS) {
    const el = card.querySelector<Field>(`[data-product-field="${name}"]`);
    const value = item[name] ?? "";
    if (!el || value === "") continue;
    if (name !== "price") {
      el.value = value;
      continue;
    }
    const amount = parseAmount(value);
    el.value = amount > 0 ? formatDepositDisplay(amount) : "";
  }
}

function fillSpecRows(card: Element, item: SavedItem): void {
  const specRows = item.spec_rows?.length ? item.spec_rows : [{}];
  setSpecRowCount(card, specRows.length);
  const rowEls = card.querySelectorAll("[data-spec-row]");
  specRows.forEach((specRow, index) => {
    for (const name of SPEC_FIELDS) {
      const el = rowEls[index]?.querySelector<Field>(`[data-product-field="${name}"]`);
      if (el) el.value = specRow[name] ?? "";
    }
  });
  refreshSpecWidthPreviews(card);
}

function fillProductCard(card: Element | null, item: SavedItem | null): void {
  if (!card || !item) return;
  fillPlainFields(card, item);
  fillSpecRows(card, item);
  ask<CardAttachments>('FomsWizardAttachments')?.applyAttachments(card, item.attachments);
}

export function expandWizardCard(card: Element): void {
  card.classList.remove("foms-product-item--collapsed");
  card.querySelector("[data-foms-product-toggle], .foms-product-item__head")?.setAttribute("aria-expanded", "true");
  const expand = card.querySelector(".foms-product-item__expand");
  if (expand) expand.textContent = "▴";
}

/** 화면을 움직이지 않고 커서를 둔다. */
export function focusInPlace(el: HTMLElement): void {
  try {
    el.focus({ preventScroll: true });
  } catch {
    el.focus(); // 화면을 붙들어 두지 못하는 옛 브라우저
  }
}

/** 제품명이 빈 카드가 접혀 있거나 화면 밖이면 무엇이 비었는지 모르므로, 펼쳐서 보여 주고 커서를 둔다. */
export function revealEmptyProductCard(card: Element): void {
  expandWizardCard(card);
  const nameEl = card.querySelector<HTMLElement>(PRODUCT_NAME);
  if (!nameEl) return;
  try {
    nameEl.scrollIntoView({ block: "center", behavior: "smooth" });
  } catch {
    nameEl.scrollIntoView(); // 부드럽게 옮기지 못하는 옛 브라우저
  }
  window.setTimeout(() => focusInPlace(nameEl), 50);
}

export function findFirstEmptyProductCard(root: Element): { count: number; firstEmpty: Element | null } {
  const cards = [...(root.querySelector("#foms-wizard-products")?.querySelectorAll(CARD) ?? [])];
  const firstEmpty = cards.find((card) => !readValue(card.querySelector<Field>(PRODUCT_NAME))) ?? null;
  return { count: cards.length, firstEmpty };
}

/** 저장해 둔 제품 수만큼 카드를 늘리고 값을 채운다. */
export function applyProducts(
  root: Element, items: SavedItem[] | null | undefined, draftKey: string, scheduleSave: SaveDraft,
): void {
  const container = root.querySelector("#foms-wizard-products");
  if (!items?.length || !container) return;
  while (container.querySelectorAll(CARD).length < items.length) {
    cloneProductCard(container, draftKey, scheduleSave);
  }
  items.forEach((item, index) => fillProductCard(container.querySelector(`[data-product-index="${index}"]`), item));
  renumberProductCards(container);
}
