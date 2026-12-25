/** 지금 연 주문과 저장 상태, 화면에서 자주 찾는 자리. */
import { setCompleteVisible } from './complete';
import type { OpenOrder } from './model';
import { isMeasureStage } from './order-values';

export const AUTOSAVE_DEBOUNCE_MS = 1500;
const DETAIL_SELECTOR = ".foms-tablet-measure-detail";
const INJECT_SELECTOR = "[data-foms-tablet-measure-detail]";
const STATUS_SELECTOR = "[data-foms-tablet-measure-status]";

/** 지금 양식에 열린 주문 하나. 다른 손님을 고르면 통째로 바뀐다. */
// 주문을 열기 전에는 비어 있다. 빈 채로 불릴 수 있는 함수는 스스로 `if (!state)` 로 먼저 확인한다.
export let state = null as unknown as OpenOrder;

/** 새로 연 주문으로 바꾼다. */
export function setState(next: OpenOrder): void {
  state = next;
}

/** 이 양식이 붙어 있는 화면. 다른 화면으로 옮기면 문서에서 떨어져 나간다. */
let screen: HTMLElement | null = null;

export function enterScreen(root: HTMLElement): void {
  screen = root;
}

/** 자리를 찾을 곳. 떠난 화면의 늦은 답이 새로 연 화면을 고치지 않게 제 화면 안에서만 찾는다. */
export function place(): ParentNode {
  return screen ?? document;
}

/** 다른 화면으로 옮겼는가. */
export function hasLeft(): boolean {
  return !!screen && !screen.isConnected;
}

/** 그 주문이 아직 이 화면에 열려 있는가. 서버의 늦은 답은 이것이 참일 때만 화면에 보인다. */
export function isOpen(orderId: string): boolean {
  return !hasLeft() && !!state && state.orderId === orderId;
}

export function structuredUrl(id: string): string {
  return "/api/orders/" + encodeURIComponent(id) + "/structured";
}

export function attachmentsUrl(id: string): string {
  return "/api/orders/" + encodeURIComponent(id) + "/attachments?category=measurement";
}

export function attachmentsUploadUrl(id: string): string {
  return "/api/orders/" + encodeURIComponent(id) + "/attachments";
}

export function estimateIframeSrc(id: string): string {
  return (
    "/edit/" +
    encodeURIComponent(id) +
    "?open=erp-estimate&embedded=1&return_to=erp_measurement_dashboard"
  );
}

export function calcIframeSrc(id: string, name: string | null | undefined): string {
  return (
    "/wdcalculator?embedded=1&order_id=" +
    encodeURIComponent(id) +
    "&customer_name=" +
    encodeURIComponent(name || "")
  );
}

// ── 화면에서 자주 찾는 자리 ───────────────────────────────────────────────────────
function detailEl(): HTMLElement | null {
  return place().querySelector<HTMLElement>(DETAIL_SELECTOR);
}

export function injectEl(): HTMLElement | null {
  return place().querySelector<HTMLElement>(INJECT_SELECTOR);
}

function statusEl(): HTMLElement | null {
  const d = detailEl();
  return d ? d.querySelector<HTMLElement>(STATUS_SELECTOR) : null;
}

export function formEl(): HTMLElement | null {
  const inj = injectEl();
  return inj ? inj.querySelector<HTMLElement>("[data-foms-tmf]") : null;
}

export function chromeQuery<T extends HTMLElement = HTMLElement>(sel: string): T | null {
  const d = detailEl();
  return d ? d.querySelector<T>(sel) : null;
}

export function setStatus(text?: string | null, kind?: string): void {
  const el = statusEl();
  if (!el) return;
  el.textContent = text || "";
  el.className = "foms-tmf-status foms-tablet-measure-actions__status" + (kind ? " foms-tmf-status--" + kind : "");
  el.hidden = !text;
}

// 위쪽 막대의 "자동저장됨 · 방금" 표시.
export function showAutosaveBadge(label?: string): void {
  const badge = chromeQuery("[data-foms-tmf-autosave]");
  const txt = chromeQuery("[data-foms-tmf-autosave-text]");
  if (txt) txt.textContent = label || "자동저장됨 · 방금";
  if (badge) badge.hidden = false;
}

export function hideAutosaveBadge(): void {
  const badge = chromeQuery("[data-foms-tmf-autosave]");
  if (badge) badge.hidden = true;
}

export function renderTopbarId(): void {
  const num = chromeQuery("[data-foms-tmf-ordernum]");
  if (num) num.textContent = state ? "#" + state.orderId : "";
}

// 지금 탭에 맞춰 탭 단추와 완료 단추를 맞춘다. 두 단추는 다시 그리는 자리 밖에 있어 그대로 남는다.
export function syncTabButtons(): void {
  if (!state) return;
  const tabs = detailEl() ? (detailEl() as HTMLElement).querySelectorAll("[data-foms-tmf-tab]") : [];
  Array.prototype.forEach.call(tabs, function (b: Element) {
    const on = b.getAttribute("data-foms-tmf-tab") === state.activeTab;
    b.classList.toggle("is-active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  });
  // "도면 단계로 넘기기"는 실측 단계 주문에서만 보인다.
  setCompleteVisible(isMeasureStage());
}

export function isEditable(): boolean {
  // 주문 문서가 있는 주문만 고칠 수 있다. 예전 주문에는 꼭 있어야 하는 값(고객 · 전화 · 주소 · 제품)이 없어
  // 서버가 저장을 거절하므로, 고치지 못하게 막고 안내한다.
  const sd = state && state.structured;
  if (!sd || typeof sd !== "object") return false;
  const hasItems = Array.isArray(sd.items) && sd.items.length > 0;
  const hasParties = sd.parties && typeof sd.parties === "object";
  return (hasItems || hasParties) as boolean;
}
