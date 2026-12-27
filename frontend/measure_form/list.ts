/** 왼쪽 손님 목록에서 고르고 맨 위 단추를 양식에 잇는다. */
import { listen } from '../shell/listen';
import { requestComplete } from './complete';
import { load } from './load';
import { requestDraft, requestSave } from './save';
import { requestChannelPush } from './send';
import { switchTab } from './tabs';

const MQ = window.matchMedia(
  "(min-width: 992px) and (orientation: landscape) and (pointer: coarse)"
);

// 화면 크기가 맞아도 태블릿용 CSS 가 실려야 이 화면을 쓴다. 그 CSS 가 body 에 --foms-tablet-ui: ready 를 적는다.
let _uiReady = false;

function tabletUiReady(): boolean {
  if (_uiReady) return true;
  const body = document.body;
  if (!body) return false;
  const v = window.getComputedStyle(body).getPropertyValue("--foms-tablet-ui");
  if (v && v.trim() === "ready") _uiReady = true;
  return _uiReady;
}

/** 가로로 든 태블릿에서만 참이다. 폰 · 세로 · PC 에서는 이 목록의 단추가 아무 일도 하지 않는다. */
export function cohortActive(): boolean {
  return MQ.matches && tabletUiReady();
}

export const CARD_SELECTOR = ".foms-tablet-measure-card[data-order-id]";
export const LIST_SELECTOR = ".foms-tablet-measure-list";
const DETAIL_SELECTOR = ".foms-tablet-measure-detail";
export const CHIP_SELECTOR = ".foms-tablet-measure-chip[data-measure-bucket]";
export const SEARCH_SELECTOR = "[data-foms-tablet-measure-search]";
export const FILTER_EMPTY_SELECTOR = "[data-foms-tablet-measure-filter-empty]";

// 고른 손님을 보여 주는 위쪽 막대와 아래쪽 단추 줄.
const CONTEXT_SELECTOR = "[data-foms-tablet-measure-context]";
const CONTEXT_NAME_SELECTOR = "[data-foms-tablet-measure-context-name]";
const CONTEXT_STAGE_SELECTOR = "[data-foms-tablet-measure-context-stage]";
const CONTEXT_CALL_SELECTOR = "[data-foms-tablet-measure-context-call]";
const CONTEXT_NAV_SELECTOR = "[data-foms-tablet-measure-context-nav]";
const ACTIONS_SELECTOR = "[data-foms-tablet-measure-actions]";
const SAVE_BTN_SELECTOR = "[data-foms-tablet-measure-save]";
const COMPLETE_BTN_SELECTOR = "[data-foms-tablet-measure-complete]";
const TABS_NAV_SELECTOR = "[data-foms-tmf-tabs]";
const TAB_SELECTOR = "[data-foms-tmf-tab]";
const CHANNEL_SELECTOR = "[data-foms-tmf-channel]";
const DRAFT_SELECTOR = "[data-foms-tmf-draft]";

const attributeOf = (card: Element, name: string): string => (card.getAttribute(name) || "").trim();

function showStage(ctx: Element, card: Element): void {
  const stageEl = ctx.querySelector<HTMLElement>(CONTEXT_STAGE_SELECTOR);
  if (!stageEl) return;
  const label = attributeOf(card, "data-stage-label");
  const modifier = card.getAttribute("data-stage-modifier") || "--received";
  stageEl.textContent = label;
  stageEl.className = "foms-stage-badge foms-stage-badge" + modifier + " foms-tablet-measure-context__stage";
  stageEl.hidden = !label;
}

// 갈 곳이 없는 단추는 감춘다.
function showLink(ctx: Element, selector: string, href: string): void {
  const link = ctx.querySelector<HTMLAnchorElement>(selector);
  if (!link) return;
  if (href) link.href = href;
  else link.removeAttribute("href");
  link.hidden = !href;
}

function reveal(section: Element, selector: string): void {
  const el = section.querySelector<HTMLElement>(selector);
  if (el) el.hidden = false;
}

// 고른 손님의 이름 · 단계 · 전화 · 길 찾기를 위쪽 막대에 채우고, 감춰 둔 탭과 아래쪽 단추를 보인다.
function populateContext(card: Element): void {
  const section = document.querySelector(DETAIL_SELECTOR);
  const ctx = section?.querySelector<HTMLElement>(CONTEXT_SELECTOR);
  if (!section || !ctx) return;
  const phone = attributeOf(card, "data-phone");
  const addr = attributeOf(card, "data-nav-address");
  const nameEl = ctx.querySelector(CONTEXT_NAME_SELECTOR);
  if (nameEl) nameEl.textContent = card.getAttribute("data-customer-name") || "-";
  showStage(ctx, card);
  showLink(ctx, CONTEXT_CALL_SELECTOR, phone && "tel:" + phone.replace(/[^0-9+]/g, ""));
  showLink(ctx, CONTEXT_NAV_SELECTOR, addr && "https://map.naver.com/v5/search/" + encodeURIComponent(addr));
  ctx.hidden = false;
  reveal(section, ACTIONS_SELECTOR);
  reveal(section, TABS_NAV_SELECTOR);
}

function markActive(card: Element): void {
  const cards = document.querySelectorAll(CARD_SELECTOR);
  Array.prototype.forEach.call(cards, function (el: Element) {
    el.classList.remove("is-active");
  });
  card.classList.add("is-active");
}

function selectCard(card: Element): void {
  const orderId = card.getAttribute("data-order-id");
  if (!orderId) return;
  markActive(card);
  populateContext(card);
  void load(orderId, {
    editUrl: card.getAttribute("data-edit-url") || "",
    customerName: card.getAttribute("data-customer-name") || "",
  });
}

/** 화면을 열면 첫 손님을 골라 오른쪽이 비어 있지 않게 한다. */
export function autoSelect(): void {
  if (!cohortActive()) return;
  const list = document.querySelector(LIST_SELECTOR);
  if (!list) return;
  if (document.querySelector(CARD_SELECTOR + ".is-active")) return; // 이미 고른 손님이 있다
  const first = document.querySelector(CARD_SELECTOR);
  if (first) selectCard(first);
}

// 양식 바깥에 있는 단추. 전화와 길 찾기는 그냥 링크라 여기서 다루지 않는다.
const BUTTONS: readonly [selector: string, run: (button: Element) => void][] = [
  [TAB_SELECTOR, (button) => { switchTab(button.getAttribute("data-foms-tmf-tab") ?? ""); }],
  [SAVE_BTN_SELECTOR, () => { requestSave(); }],
  [COMPLETE_BTN_SELECTOR, () => { requestComplete(); }],
  [DRAFT_SELECTOR, () => { requestDraft(); }],
  [CHANNEL_SELECTOR, () => { requestChannelPush(); }],
];

function onClick(ev: MouseEvent): void {
  const target = ev.target;
  if (!cohortActive() || !(target instanceof Element)) return;
  for (const [selector, run] of BUTTONS) {
    const button = target.closest(selector);
    if (!button?.closest(DETAIL_SELECTOR)) continue;
    ev.preventDefault();
    run(button);
    return;
  }
  const card = target.closest(CARD_SELECTOR);
  if (!card?.closest(LIST_SELECTOR)) return;
  ev.preventDefault();
  selectCard(card);
}

// Ctrl(⌘)+S 는 브라우저의 저장 창 대신 주문을 저장한다. 양식이 열려 있을 때만 가로챈다.
function onKeydown(ev: KeyboardEvent): void {
  if (!cohortActive()) return;
  const key = ev.key || "";
  if (!(ev.ctrlKey || ev.metaKey) || (key !== "s" && key !== "S")) return;
  if (!document.querySelector(DETAIL_SELECTOR)?.querySelector("[data-foms-tmf]")) return;
  ev.preventDefault();
  requestSave();
}

/** 손님 카드 · 탭 · 저장 · 실측 완료 · 임시 저장 · 채널톡 단추와 Ctrl+S 를 듣는다. */
export function startList(leaving: AbortSignal): void {
  listen(leaving, document, "click", onClick);
  listen(leaving, document, "keydown", onKeydown, { capture: true });
}
