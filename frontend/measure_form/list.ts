/** 왼쪽 손님 목록에서 고르고 맨 위 단추를 양식에 잇는다. */

const MQ = window.matchMedia(
  "(min-width: 992px) and (orientation: landscape) and (pointer: coarse)"
);

// 코호트 게이트 = MQ AND CSS 마커(--foms-tablet-ui:ready). 마커는 시트 CSS가
// body.erp-mobile-v2-layout 에 정의(v2 번들 로드 여부에서 파생 — defect 1, 이중 정의 금지).
let _uiReady = false;

function tabletUiReady() {
  if (_uiReady) return true;
  const body = document.body;
  if (!body) return false;
  const v = window.getComputedStyle(body).getPropertyValue("--foms-tablet-ui");
  if (v && v.trim() === "ready") _uiReady = true;
  return _uiReady;
}

function cohortActive() {
  return MQ.matches && tabletUiReady();
}

export const CARD_SELECTOR = ".foms-tablet-measure-card[data-order-id]";
export const LIST_SELECTOR = ".foms-tablet-measure-list";
const DETAIL_SELECTOR = ".foms-tablet-measure-detail";
export const CHIP_SELECTOR = ".foms-tablet-measure-chip[data-measure-bucket]";
export const SEARCH_SELECTOR = "[data-foms-tablet-measure-search]";
export const FILTER_EMPTY_SELECTOR = "[data-foms-tablet-measure-filter-empty]";

// 컨텍스트 바 / 액션바 앵커·컨트롤(카드 선택 시 채움 / 전용 폼 모듈 트리거).
const CONTEXT_SELECTOR = "[data-foms-tablet-measure-context]";
const CONTEXT_NAME_SELECTOR = "[data-foms-tablet-measure-context-name]";
const CONTEXT_STAGE_SELECTOR = "[data-foms-tablet-measure-context-stage]";
const CONTEXT_CALL_SELECTOR = "[data-foms-tablet-measure-context-call]";
const CONTEXT_NAV_SELECTOR = "[data-foms-tablet-measure-context-nav]";
const ACTIONS_SELECTOR = "[data-foms-tablet-measure-actions]";
const SAVE_BTN_SELECTOR = "[data-foms-tablet-measure-save]";
const COMPLETE_BTN_SELECTOR = "[data-foms-tablet-measure-complete]";
// 목업 frame13 크롬(상단 바 탭 / 하단 채널톡·임시저장) — 폼 공개 API 로 위임.
const TABS_NAV_SELECTOR = "[data-foms-tmf-tabs]";
const TAB_SELECTOR = "[data-foms-tmf-tab]";
const CHANNEL_SELECTOR = "[data-foms-tmf-channel]";
const DRAFT_SELECTOR = "[data-foms-tmf-draft]";

// 카드 data-* → 컨텍스트 바 채움. 전화=tel: 링크, 내비=naver map 웹 URL(새 탭).
// 값이 없으면 해당 버튼/배지를 숨긴다.
function populateContext(card) {
  const section = document.querySelector(DETAIL_SELECTOR);
  if (!section) return;
  const ctx = section.querySelector(CONTEXT_SELECTOR);
  if (!ctx) return;
  const name = card.getAttribute("data-customer-name") || "-";
  const phone = (card.getAttribute("data-phone") || "").trim();
  const addr = (card.getAttribute("data-nav-address") || "").trim();
  const stageLbl = (card.getAttribute("data-stage-label") || "").trim();
  const stageMod = card.getAttribute("data-stage-modifier") || "--received";

  const nameEl = ctx.querySelector(CONTEXT_NAME_SELECTOR);
  if (nameEl) nameEl.textContent = name;

  const stageEl = ctx.querySelector(CONTEXT_STAGE_SELECTOR);
  if (stageEl) {
    stageEl.textContent = stageLbl;
    stageEl.className =
      "foms-stage-badge foms-stage-badge" + stageMod + " foms-tablet-measure-context__stage";
    stageEl.hidden = !stageLbl;
  }

  const callEl = ctx.querySelector(CONTEXT_CALL_SELECTOR);
  if (callEl) {
    if (phone) {
      callEl.href = "tel:" + phone.replace(/[^0-9+]/g, "");
      callEl.hidden = false;
    } else {
      callEl.removeAttribute("href");
      callEl.hidden = true;
    }
  }

  const navEl = ctx.querySelector(CONTEXT_NAV_SELECTOR);
  if (navEl) {
    if (addr) {
      navEl.href = "https://map.naver.com/v5/search/" + encodeURIComponent(addr);
      navEl.hidden = false;
    } else {
      navEl.removeAttribute("href");
      navEl.hidden = true;
    }
  }

  ctx.hidden = false;
  const actions = section.querySelector(ACTIONS_SELECTOR);
  if (actions) actions.hidden = false;
  // 외부 탭(주문/계산기/견적서) 크롬 노출 — 탭 활성 상태·계산기 토글 표시는 폼 모듈이 소유.
  const tabs = section.querySelector(TABS_NAV_SELECTOR);
  if (tabs) tabs.hidden = false;
}

// [저장] → 전용 폼 모듈의 명시 저장(read-merge-write PUT + 충돌 가드). 상태 표시는 폼 모듈 소유.
function triggerSave() {
  if (window.FomsTabletMeasureForm && typeof window.FomsTabletMeasureForm.requestSave === "function") {
    window.FomsTabletMeasureForm.requestSave();
  } else {
    console.warn("[foms-tablet-measure] FomsTabletMeasureForm 미로드 — 저장 트리거 불가");
  }
}

// [실측 완료] → 전용 폼 모듈이 2-tap 확인 후 저장 → MEASURE 퀘스트 승인 API 호출(서버가 단계 전환).
function triggerComplete() {
  if (window.FomsTabletMeasureForm && typeof window.FomsTabletMeasureForm.requestComplete === "function") {
    window.FomsTabletMeasureForm.requestComplete();
  } else {
    console.warn("[foms-tablet-measure] FomsTabletMeasureForm 미로드 — 실측 완료 트리거 불가");
  }
}

// 목업 frame13 크롬 → 폼 공개 API 위임(폼 모듈이 렌더·데이터·상태 소유). 미로드 시 무동작(방어).
function formApi(name) {
  return window.FomsTabletMeasureForm && typeof window.FomsTabletMeasureForm[name] === "function"
    ? window.FomsTabletMeasureForm[name]
    : null;
}

function triggerDraft() {
  const fn = formApi("requestDraft");
  if (fn) fn();
}

function triggerChannel() {
  const fn = formApi("requestChannelPush");
  if (fn) fn();
}

function triggerTab(tab) {
  const fn = formApi("switchTab");
  if (fn) fn(tab);
}

function markActive(card) {
  const cards = document.querySelectorAll(CARD_SELECTOR);
  Array.prototype.forEach.call(cards, function (el) {
    el.classList.remove("is-active");
  });
  if (card) card.classList.add("is-active");
}

function selectCard(card) {
  if (!card) return;
  const orderId = card.getAttribute("data-order-id");
  if (!orderId) return;
  if (!window.FomsTabletMeasureForm || typeof window.FomsTabletMeasureForm.load !== "function") {
    console.error("[foms-tablet-measure] FomsTabletMeasureForm 미로드 — 실측 폼 로드 중단");
    return;
  }
  markActive(card);
  populateContext(card);
  // 전용 폼 모듈이 detail 스크롤 영역에 GET /structured 로 폼을 렌더한다(컨텍스트 바·액션바는 형제라 생존).
  window.FomsTabletMeasureForm.load(orderId, {
    editUrl: card.getAttribute("data-edit-url") || "",
    customerName: card.getAttribute("data-customer-name") || "",
  });
}

// 최초 진입/리스트 재렌더 시 첫 카드 자동 선택(빈 detail 방지).
function autoSelect() {
  if (!cohortActive()) return;
  const list = document.querySelector(LIST_SELECTOR);
  if (!list) return;
  if (document.querySelector(CARD_SELECTOR + ".is-active")) return; // 이미 선택됨
  const first = document.querySelector(CARD_SELECTOR);
  if (first) selectCard(first);
}
