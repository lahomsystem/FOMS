/** 남겨 둔 저장본을 되살릴지 묻는다. */
import { ask } from '../../shell/hub';
import { erpFillOrderForm } from '../shared/fill';
import { erpBindAutosizeTextareas } from '../shared/item-rows';
import type { LoadedPage } from '../shared/load';
import { erpIsDraftBackedOrder } from '../shared/order-id';
import { erpUpdatePaymentConfirmUI } from '../shared/payment-marks';
import { erpCarryLocalOnlyKeys } from '../shared/save';
import type { OrderDocument } from '../shared/types';
import { captureEditBaseline, editBaselineJson, isEditPayloadDirty } from './baseline';
import { draftToken, hasItemPricing, hasMeaningfulContent } from './collect';
import { type KeptWork, EDIT_SNAP_FORMAT, isAddDraftMode, isEditMode, saveEditLocal, saveLocal } from './kept';
import { GET_DRAFT_URL, beaconFlush, localTimer, resendUnsent, saveServer, schedule, serverTimer } from './save';
import { showRestoreBanner } from './resume';
import { collectWaiting, offerWaiting, waiting } from './waiting';

/** 감추기를 기다리는 타이머를 표시 요소에 매달아 둔다. */
type Indicator = HTMLElement & { __hideTimer?: ReturnType<typeof setTimeout> };

/** 주문 단계. 옛 작업본에는 없을 수 있다. */
type Stage = string | null | undefined;

/** 서버에 남아 있는 새 주문의 초안. */
interface FoundDraft {
  order_id: number;
  draft_token: string;
  has_content: boolean;
  updated_at_ms: number | null;
  updated_at?: string | null;
}

/** 저장 표시를 잠깐 띄웠다가 감춘다. */
export function showIndicator(text: string, ms?: number): void {
  const el: Indicator | null = document.getElementById("erp-autosave-indicator");
  if (!el) return;
  el.textContent = text || "✓ 자동저장됨";
  el.classList.remove("d-none");
  clearTimeout(el.__hideTimer);
  el.__hideTimer = setTimeout(function () {
    el.classList.add("d-none");
  }, ms || 2200);
}

/** 폼에 쓰는 것을 지켜보고, 화면을 떠날 때와 다시 이어질 때를 챙긴다. 화면이 열려 있는 동안 한 번만 부른다. */
export function bindInputs(): void {
  const pane = document.getElementById("erp-order");
  if (!pane) return;
  // 나중에 더하는 품목 줄까지 들리게 바깥에서 듣는다.
  pane.addEventListener("input", schedule, true);
  pane.addEventListener("change", schedule, true);
  pane.addEventListener(
    "click",
    function (event) {
      const target = event.target instanceof Element && event.target.closest(".erp-payment-confirm-btn");
      if (!target) return;
      setTimeout(schedule, 0);
    },
    true
  );
  // 칸을 떠나면 기다리지 않고 바로 적는다.
  pane.addEventListener(
    "blur",
    function () {
      if (isAddDraftMode()) {
        clearTimeout(serverTimer);
        saveServer();
      } else if (isEditMode()) {
        clearTimeout(localTimer);
        saveEditLocal();
      }
    },
    true
  );
  window.addEventListener("beforeunload", function () {
    if (isAddDraftMode()) {
      beaconFlush();
    } else if (isEditMode()) {
      saveEditLocal();
    }
  });
  window.addEventListener("online", resendUnsent); // perf-ok: start.ts 의 started 표시로 탭마다 한 번만 묶는다
  // 휴대폰에서 다른 앱으로 가거나 전화를 받으면 beforeunload 가 오지 않으므로, 화면이 가려질 때 적는다.
  document.addEventListener("visibilitychange", function () { // perf-ok: start.ts 의 started 표시로 탭마다 한 번만 묶는다
    if (document.visibilityState !== "hidden") {
      resendUnsent();
      return;
    }
    if (isAddDraftMode()) {
      saveLocal();
      beaconFlush();
    } else if (isEditMode()) {
      saveEditLocal();
    }
  });
}

/** 얼마 전인지 짧게 적는다. 밀리초 숫자와 서버가 준 글을 모두 받는다. */
export function relTime(value: number | string | null | undefined): string {
  try {
    let d;
    if (typeof value === "number") {
      d = new Date(value);
    } else if (typeof value === "string" && value) {
      // 서버가 준 글은 날짜와 시각 사이가 빈칸이다. 이 기기의 시각으로 읽는다.
      d = new Date(value.replace(" ", "T"));
      if (isNaN(d.getTime())) d = new Date(value);
    } else {
      d = new Date();
    }
    if (isNaN(d.getTime())) return "";
    const diff = Math.max(0, Date.now() - d.getTime());
    const min = Math.floor(diff / 60000);
    if (min < 1) return "방금 전";
    if (min < 60) return min + "분 전";
    const hr = Math.floor(min / 60);
    if (hr < 24) return hr + "시간 전";
    if (hr < 48) return "어제";
    return d.getMonth() + 1 + "월 " + d.getDate() + "일";
  } catch {
    return "";
  }
}

/** 하나를 버린 뒤, 그보다 먼저 쓰던 것도 안내했으면(offered) 까닭을 알린다. */
export function offerNext(offered: boolean): void {
  if (offered) showIndicator("버렸습니다. 그보다 먼저 쓰던 내용도 남아 있습니다.", 6000);
}

/**
 * 작업본을 폼에 되살린다. 서버에서 불러올 때와 같은 함수(erpFillOrderForm)로 채워 어느 칸도 빠지지 않는다.
 * 폼에 없는 것(입금 확인 · 도면 상태 · 알림 보낸 기록 …)은 서버에서 막 불러온 화면 사본을 그대로 쓴다 — 작업본에 든 것은
 * 쓰던 때의 옛 값이다. 새 주문과 초안은 작업본이 전부라 거기서 가져온다.
 */
export function applyLocalSnapshot(snap: KeptWork): void {
  if (!snap || !snap.payload) return;
  const mine: OrderDocument = snap.payload.structured_data || {};
  const saved: OrderDocument = (!erpIsDraftBackedOrder() && window.__erpLastStructuredData) || mine;
  const sd = Object.assign({}, mine, {
    workflow: { stage: restoredStage((saved.workflow || {}).stage, (mine.workflow || {}).stage, snap.base_stage) },
    shipment: {
      construction_workers: (mine.shipment || {}).construction_workers,
      item_workers: (saved.shipment || {}).item_workers,
    },
  });
  erpCarryLocalOnlyKeys(sd, saved); // '도면 없음' 칸은 도면 상태를 보고 잠근다

  erpFillOrderForm(Object.assign({}, snap.payload, { structured_data: sd }));
  erpUpdatePaymentConfirmUI("deposit", saved.payment || {});
  erpUpdatePaymentConfirmUI("balance", saved.payment || {});
  erpBindAutosizeTextareas(document.getElementById("erp-order") || document);

  // 견적서에 손으로 넣은 줄은 폼 칸이 아니라 화면 사본에 있다.
  if (mine.estimate_preview) saved.estimate_preview = mine.estimate_preview;
  window.__erpLastStructuredData = saved; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
  (window as LoadedPage).__erpStructuredLoadSucceeded = true; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
  ask<() => void>('erpInvalidateEstimateCache')?.();
}

/**
 * 이어쓸 때 보여 줄 단계. 쓰던 사람이 한 칸 올려 둔 것만 살리고, 그 밖에는 지금 서버 단계다(저장할 때와 같은 규칙).
 * 작업본의 단계가 쓰던 때의 서버 단계(baseStage) 그대로면 단계는 안 건드린 것이다.
 */
function restoredStage(savedStage: Stage, mineStage: Stage, baseStage: Stage): string {
  // 단계 고르기 스크립트는 주문서 화면이 늘 함께 싣는다.
  const raised = mineStage !== baseStage
    && ask<{ classifyMove: (from: Stage, to: Stage) => string }>('FOMS_STAGE_OVERRIDE')!.classifyMove(savedStage, mineStage) === "advance";
  return (raised ? mineStage : savedStage || mineStage) || "";
}

/** 새 주문: 쓰다 만 초안이 있으면 안내한다. 안내했으면 true 로 끝나는 약속을 돌려준다. */
export function offerAddDraft(): Promise<boolean> {
  if (!isAddDraftMode()) return Promise.resolve(false);
  // 다른 기기에서 쓰던 것도 있으니 서버의 초안부터 본다.
  return fetch(GET_DRAFT_URL + "?draft_token=" + encodeURIComponent(draftToken()), {
    credentials: "same-origin",
  })
    .then(function (res) {
      return res.json();
    })
    .then(function (data: { success?: boolean; draft?: FoundDraft | null } | null) {
      const draft = data && data.success && data.draft;
      // 답하기 전에 이 화면에서 쓰기 시작한 초안은 지금 쓰는 글이라 안내하지 않는다.
      if (draft && draft.has_content && draft.order_id !== window.ORDER_ID) {
        // 브라우저에는 대개 그 초안의 사본이 남아 있다. 사본은 치우고, 서버에 못 간 글만 기다리게 둔다 — 다른 글이거나,
        // 연결이 끊긴 동안 그 초안에 더 쓴 글(newer)이다.
        const isCopy = function (snap: KeptWork) {
          return snap.order_id === draft.order_id || snap.payload.draft_token === draft.draft_token;
        };
        collectWaiting(function (snap) {
          return hasMeaningfulContent(snap.payload) && (!isCopy(snap) || snap.ts > (draft.updated_at_ms ?? 0));
        });
        const newer = waiting.filter(isCopy)[0];
        showRestoreBanner("server", {
          order_id: draft.order_id,
          newer: newer,
          timeText: relTime(newer ? newer.ts : draft.updated_at_ms || draft.updated_at),
        });
        return true;
      }
      return offerLocalDrafts(); // 서버에 초안이 없으면 이 기기에 남은 것을 본다.
    })
    .catch(offerLocalDrafts);
}

/** 새 주문: 서버에 못 간 작업본이 이 브라우저에 있으면 안내한다. */
function offerLocalDrafts(): boolean {
  collectWaiting(function (snap) { return hasMeaningfulContent(snap.payload); });
  return offerWaiting();
}

/**
 * 옛 화면이 남긴, 믿을 수 없는 작업본인가. 옛 화면은 단가 묶음이 붙는 주문이면 열어 보기만 해도 작업본을
 * 남겼다. 그사이 다른 직원이 주문을 고쳤으면 진짜로 고치던 내용인지 구별할 수 없고, 이어쓰면 다른 직원이
 * 고친 내용이 되돌아가므로 버린다.
 */
function isOldFalseEditSnap(snap: KeptWork): boolean {
  return snap.format !== EDIT_SNAP_FORMAT && hasItemPricing(snap.payload);
}

/**
 * 편집 모드: 저장하지 않고 나간 작업본이 있으면 안내한다. 지난번에 답을 안 한 것도 함께 본다.
 */
export function maybeOfferEditRestore(): void {
  if (!isEditMode()) return;
  if (!editBaselineJson) captureEditBaseline();
  collectWaiting(function (snap) { return !isOldFalseEditSnap(snap) && isEditPayloadDirty(snap.payload); });
  offerWaiting();
}
