/** 단계를 넘기고 첫 칸에 커서를 둔다. */
import { expandWizardCard, findFirstEmptyProductCard, focusInPlace } from './product-cards';
import { renderSummary } from './summary';
import type { Field } from './types';

export const MAX_STEP = 4;

/** 커서를 저절로 두지 않을 칸. 날짜와 시간은 커서만 두어도 고르는 창이 화면을 덮는 기기가 있어 직원이 누르게 둔다. */
const FOCUS_SKIP_TYPES = [
  "hidden", "submit", "button", "reset", "image", "file", "checkbox", "radio",
  "date", "time", "datetime-local", "month", "week",
];

function acceptsTyping(field: Field): boolean {
  if (field.disabled || ("readOnly" in field && field.readOnly)) return false;
  return field.getAttribute("tabindex") !== "-1" && !FOCUS_SKIP_TYPES.includes(field.type);
}

/** 숨은 단계나 접힌 카드에 있는 칸, 크기를 없애 감춘 칸을 거른다. */
function isOnScreen(field: Field): boolean {
  if (field.closest("[hidden]") || !field.offsetParent) return false;
  const rect = field.getBoundingClientRect();
  return rect.width >= 2 && rect.height >= 2;
}

/** 지금 바로 글을 적을 수 있는 칸인지 본다. */
function isFocusableField(el: Element): el is Field {
  if (!el.matches("input, select, textarea")) return false;
  const field = el as Field;
  return acceptsTyping(field) && isOnScreen(field);
}

/** 그 단계에서 보이는 첫 칸을 찾는다. 요약처럼 적을 칸이 없는 단계면 null 이다. */
function findFirstFocusableField(root: Element, step: number): Field | null {
  const panel = root.querySelector(`[data-wizard-step="${step}"]`);
  if (!panel) return null;
  const scan = (): Field | null => [...panel.querySelectorAll("input, select, textarea")].find(isFocusableField) ?? null;
  const hit = scan();
  if (hit) return hit;
  // 제품 카드가 모두 접혀 있으면 보이는 칸이 없다. 빈 카드를 펼치고 다시 찾되, 다른 단계의 카드는 건드리지 않는다.
  const card = findFirstEmptyProductCard(root).firstEmpty ?? panel.querySelector("[data-product-index]");
  if (!card || !panel.contains(card)) return null;
  expandWizardCard(card);
  return scan();
}

/** 적힌 글이 있으면 커서를 끝에 둔다. */
function moveCaretToEnd(field: Field): void {
  if (!("setSelectionRange" in field)) return;
  try {
    field.setSelectionRange(field.value.length, field.value.length);
  } catch {
    // 커서 자리를 정할 수 없는 칸이면 그대로 둔다
  }
}

function scrollIfOutside(field: Field): void {
  try {
    const rect = field.getBoundingClientRect();
    const height = window.innerHeight || document.documentElement.clientHeight;
    if (rect.top < 0 || rect.bottom > height) field.scrollIntoView({ block: "center" });
  } catch {
    // 옮기지 못하는 옛 브라우저에서도 커서는 이미 놓였다
  }
}

/**
 * 그 단계의 첫 칸에 커서를 둔다. 단계를 보이게 한 다음에 부른다.
 *
 * 아이폰은 단추를 누른 그 자리에서 바로 커서를 둘 때만 자판을 올린다. 그래서 타이머나 await 뒤로 미루지 않는다.
 * 초안을 되살릴 때도 단계가 바뀌는데, 그때 커서를 옮기면 적던 칸에서 튀므로 `setStep` 과 따로 둔다.
 */
export function focusStepFirstField(root: Element, step: number): void {
  // 충돌을 묻는 창이 떠 있으면 뒤쪽 칸으로 커서를 보내지 않는다.
  if (root.querySelector("#foms-wizard-conflict")?.classList.contains("is-open")) return;
  // 직원이 이미 다른 칸에 커서를 두었으면 그대로 둔다.
  const active = document.activeElement;
  if (active && root.contains(active) && isFocusableField(active)) return;
  const field = findFirstFocusableField(root, step);
  if (!field) return;
  focusInPlace(field);
  moveCaretToEnd(field);
  scrollIfOutside(field);
}

/** 아이폰이나 아이패드인지 본다. 요즘 아이패드는 맥이라고 알려 와서, 손가락으로 누르는 화면인지도 본다. */
export function isIosLike(): boolean {
  if (/iPad|iPhone|iPod/.test(navigator.userAgent)) return true;
  return navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
}

function showProgress(root: Element, step: number): void {
  const counter = root.querySelector("#foms-wizard-counter");
  if (counter) counter.textContent = `${step} / ${MAX_STEP}`;
  root.querySelectorAll(".foms-wizard__progress-seg").forEach((seg, index) => {
    seg.classList.toggle("is-done", index + 1 < step);
    seg.classList.toggle("is-current", index + 1 === step);
  });
}

export function setStep(root: Element, step: number): void {
  root.querySelectorAll("[data-wizard-step]").forEach((panel) => {
    panel.classList.toggle("is-active", parseInt(panel.getAttribute("data-wizard-step") ?? "", 10) === step);
  });
  showProgress(root, step);
  const prev = root.querySelector<HTMLButtonElement>("#foms-wizard-prev");
  if (prev) {
    prev.disabled = step <= 1;
    prev.style.opacity = step <= 1 ? "0.5" : "1";
  }
  const next = root.querySelector("#foms-wizard-next");
  if (next) next.textContent = step < MAX_STEP ? "다음 →" : "등록하고 실측 PUSH";
  if (step === MAX_STEP) renderSummary(root);
  root.setAttribute("data-current-step", String(step));
}
