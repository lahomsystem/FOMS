/** 주문 · 계산기 · 견적 탭을 그리고 고친 칸만 다시 그린다. */
import { ask } from '../shell/hub';
import { escapeHtml, formatWon, itemJasuDisplay, recomputeTotals } from './amounts';
import { renderItemBody, renderItemSpec, renderItemsCard } from './item-cards';
import {
  renderAmountsCard,
  renderConversionCard,
  renderNotesCard,
  renderOrderInfoCard,
  renderPhotosCard,
  renderScheduleCard,
} from './order-cards';
import { renderContextCard } from './order-flags';
import { isPostDrawingStage, itemsList, partyValue } from './order-values';
import { renderPhotos } from './photos';
import { calcIframeSrc, estimateIframeSrc, formEl, injectEl, isEditable, state, syncTabButtons } from './state';

// ── 렌더: 탭별 ─────────────────────────────────────────────────────
function renderNotice(inj: HTMLElement): void {
  const editHref = state.ctx && state.ctx.editUrl ? escapeHtml(state.ctx.editUrl) : "";
  inj.innerHTML =
    '<div class="foms-tmf" data-foms-tmf>' +
    '<div class="foms-tmf__notice">' +
    "<p>이 주문은 ERP 원장(구조화 데이터)이 없어 태블릿 폼으로 편집할 수 없습니다.</p>" +
    (editHref
      ? '<a class="foms-btn foms-btn--secondary" href="' + editHref + '">ERP 편집 열기</a>'
      : "") +
    "</div></div>";
}

function renderOrderTab(inj: HTMLElement): void {
  const formCol =
    '<div class="foms-tmf__ordercol">' +
    renderContextCard() +
    renderItemsCard() +
    renderPhotosCard() +
    renderNotesCard() +
    renderScheduleCard() +
    renderOrderInfoCard() +
    renderAmountsCard() +
    renderConversionCard() +
    "</div>";
  inj.innerHTML =
    '<div class="foms-tmf" data-foms-tmf data-order-id="' +
    escapeHtml(state.orderId) +
    '">' +
    '<div class="foms-tmf__banner" data-tmf-banner hidden role="alert">' +
    "<span>다른 곳에서 이 주문이 수정되었습니다. 입력한 내용은 그대로 남아 있습니다.</span>" +
    '<span><button type="button" class="foms-btn foms-btn--sm foms-btn--primary" data-tmf-overwrite>내 입력으로 저장</button> ' +
    '<button type="button" class="foms-btn foms-btn--sm foms-btn--secondary" data-tmf-refresh>최신 내용 불러오기</button></span>' +
    "</div>" +
    // 도면 단계부터는 저장할 때 서버가 도면팀에 알리고 기록도 남긴다. 그 전 단계에서는 숨겨 둔다.
    '<div class="foms-tmf__banner foms-tmf__banner--notify" data-tmf-drawing-notice' +
    (isPostDrawingStage() ? "" : " hidden") +
    '><span>도면 진행 중 — 여기서 수정하면 도면팀에 변경 내용이 자동 통지됩니다.</span></div>' +
    '<div class="foms-tmf__ordergrid">' +
    formCol +
    "</div></div>";
  renderPhotos();
}

function renderCalcTab(inj: HTMLElement): void {
  inj.innerHTML =
    '<div class="foms-tmf foms-tmf--fullpane" data-foms-tmf>' +
    '<iframe class="foms-tmf__calcframe foms-tmf__calcframe--full" src="' +
    escapeHtml(calcIframeSrc(state.orderId, partyValue("customer", "name") || ((state.ctx && state.ctx.customerName) as string | undefined))) +
    '" title="WD 계산기" loading="lazy"></iframe>' +
    "</div>";
}

function renderEstimateTab(inj: HTMLElement): void {
  const orderId = state && state.orderId;
  if (!orderId) {
    inj.innerHTML =
      '<div class="foms-tmf" data-foms-tmf><div class="foms-tmf__notice"><p>주문을 선택하세요.</p></div></div>';
    return;
  }
  inj.innerHTML =
    '<div class="foms-tmf foms-tmf--fullpane" data-foms-tmf>' +
    '<iframe class="foms-tmf__calcframe foms-tmf__calcframe--full foms-tmf__estframe" src="' +
    escapeHtml(estimateIframeSrc(orderId)) +
    '" title="견적서" loading="lazy"></iframe>' +
    "</div>";
}

export function renderActiveTab(): void {
  const inj = injectEl();
  if (!inj) return;
  if (!isEditable() && state.activeTab === "order") {
    renderNotice(inj);
    syncTabButtons();
    return;
  }
  if (state.activeTab === "calc") {
    renderCalcTab(inj);
  } else if (state.activeTab === "estimate") {
    renderEstimateTab(inj);
  } else {
    renderOrderTab(inj);
  }
  syncTabButtons();
  // 탭을 다시 그리면 알림톡 보낸 기록이 놓일 자리도 새로 생긴다. 그 자리를 채우는 스크립트에 다시 그리라고 한다.
  const renderTrace = ask<() => void>("erpAlimtalkTraceRender");
  if (typeof renderTrace === "function") renderTrace();
}

export function refreshItemBody(): void {
  const form = formEl();
  const host = form ? form.querySelector("[data-tmf-item-body]") : null;
  if (host) host.innerHTML = renderItemBody();
  // 제품 항목 수 라벨 갱신(항목 추가/삭제 시).
  const sections = form ? form.querySelectorAll(".foms-tmf__title") : [];
  Array.prototype.forEach.call(sections, function (h: Element) {
    if (/^실측 기록 · 제품 항목/.test(h.textContent || "")) {
      h.textContent = "실측 기록 · 제품 항목 " + itemsList().length;
    }
  });
}

export function refreshSpecPanel(): void {
  const form = formEl();
  const host = form ? form.querySelector("[data-tmf-spec-panel]") : null;
  if (host) host.innerHTML = renderItemSpec();
}

export function refreshJasuOnly(): void {
  const form = formEl();
  if (!form) return;
  const item = itemsList()[state.activeItem];
  const wrap = form.querySelector<HTMLElement>(".foms-tmf__jasu");
  if (!wrap) return;
  const strong = wrap.querySelector("strong");
  const jasu = itemJasuDisplay(item);
  if (strong) strong.textContent = jasu;
  wrap.hidden = !jasu;
}

export function updateDerivedAmounts(): void {
  const form = formEl();
  if (!form) return;
  const t = recomputeTotals();
  const shipEl = form.querySelector('[data-tmf-derived="shipping"]');
  const balEl = form.querySelector('[data-tmf-derived="balance"]');
  if (shipEl) shipEl.textContent = formatWon(t.shipping_price);
  if (balEl) balEl.textContent = formatWon(t.balance_amount);
}

export function switchTab(tab: string): void {
  if (!state) return;
  if (tab !== "order" && tab !== "calc" && tab !== "estimate") return;
  if (state.activeTab === tab) return;
  state.activeTab = tab;
  renderActiveTab();
}
