/** 남겨 둔 저장본을 되살릴지 묻는다. */
import { draftToken, hasItemPricing, hasMeaningfulContent } from './collect';
import { EDIT_SNAP_FORMAT, isAddDraftMode, isEditMode, saveEditLocal, saveLocal } from './kept';
import {
  GET_DRAFT_URL,
  _editBaselineJson,
  _localTimer,
  _serverTimer,
  _waiting,
  beaconFlush,
  captureEditBaseline,
  collectWaiting,
  isEditPayloadDirty,
  offerWaiting,
  resendUnsent,
  saveServer,
  schedule,
  showRestoreBanner,
} from './save';

export function showIndicator(text, ms) {
  const el = document.getElementById("erp-autosave-indicator");
  if (!el) return;
  el.textContent = text || "✓ 자동저장됨";
  el.classList.remove("d-none");
  clearTimeout(el.__hideTimer);
  el.__hideTimer = setTimeout(function () {
    el.classList.add("d-none");
  }, ms || 2200);
}

export function bindInputs() {
  const pane = document.getElementById("erp-order");
  if (!pane) return;
  // 이벤트 위임: 동적 추가되는 품목 행까지 포함.
  pane.addEventListener("input", schedule, true);
  pane.addEventListener("change", schedule, true);
  pane.addEventListener(
    "click",
    function (event) {
      const target = event.target && event.target.closest && event.target.closest(".erp-payment-confirm-btn");
      if (!target) return;
      setTimeout(schedule, 0);
    },
    true
  );
  // 필드 이탈 시 즉시 flush.
  pane.addEventListener(
    "blur",
    function () {
      if (isAddDraftMode()) {
        clearTimeout(_serverTimer);
        saveServer();
      } else if (isEditMode()) {
        clearTimeout(_localTimer);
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
  window.addEventListener("online", resendUnsent);
  // 모바일 백그라운드 전환(앱 전환/전화 수신) 시 flush — beforeunload 미발화 대비.
  document.addEventListener("visibilitychange", function () {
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

// ── 복원 배너 ──────────────────────────────────────────────────────
/** 간결한 상대 시간(모바일 가독성). 숫자 ts(ms) 또는 서버 문자열 모두 허용. */
export function relTime(value) {
  try {
    let d;
    if (typeof value === "number") {
      d = new Date(value);
    } else if (typeof value === "string" && value) {
      // 서버 "YYYY-MM-DD HH:MM:SS"는 로컬(KST 브라우저) 기준으로 파싱.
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
  } catch (e) {
    return "";
  }
}

/** 하나를 버린 뒤, 그보다 먼저 쓰던 것도 안내했으면(offered) 까닭을 알린다. */
export function offerNext(offered) {
  if (offered) showIndicator("버렸습니다. 그보다 먼저 쓰던 내용도 남아 있습니다.", 6000);
}

/**
 * 작업본을 폼에 되살린다. 서버에서 불러올 때와 같은 함수(erpFillOrderForm)로 채워 어느 칸도 빠지지 않는다.
 * 폼에 없는 것(입금 확인 · 도면 상태 · PUSH 기록 …)은 서버에서 막 불러온 화면 사본을 그대로 쓴다 — 작업본에 든 것은
 * 쓰던 때의 옛 값이다. 새 주문과 초안은 작업본이 전부라 거기서 가져온다.
 */
export function applyLocalSnapshot(snap) {
  if (!snap || !snap.payload) return;
  const mine = snap.payload.structured_data || {};
  const saved = (!window.erpIsDraftBackedOrder() && window.__erpLastStructuredData) || mine;
  const sd = Object.assign({}, mine, {
    workflow: { stage: restoredStage((saved.workflow || {}).stage, (mine.workflow || {}).stage, snap.base_stage) },
    shipment: {
      construction_workers: (mine.shipment || {}).construction_workers,
      item_workers: (saved.shipment || {}).item_workers,
    },
  });
  window.erpCarryLocalOnlyKeys(sd, saved); // '도면 없음' 칸은 도면 상태를 보고 잠근다

  window.erpFillOrderForm(Object.assign({}, snap.payload, { structured_data: sd }));
  window._erpUpdatePaymentConfirmUI("deposit", saved.payment || {});
  window._erpUpdatePaymentConfirmUI("balance", saved.payment || {});
  window.erpBindAutosizeTextareas(document.getElementById("erp-order") || document);

  // 견적서에 손으로 넣은 줄은 폼 칸이 아니라 화면 사본에 있다.
  if (mine.estimate_preview) saved.estimate_preview = mine.estimate_preview;
  window.__erpLastStructuredData = saved;
  window.__erpStructuredLoadSucceeded = true;
  if (typeof window.erpInvalidateEstimateCache === "function") window.erpInvalidateEstimateCache();
}

/**
 * 이어쓸 때 보여 줄 단계. 쓰던 사람이 한 칸 올려 둔 것만 살리고, 그 밖에는 지금 서버 단계다(저장할 때와 같은 규칙).
 * 작업본의 단계가 쓰던 때의 서버 단계(baseStage) 그대로면 단계는 안 건드린 것이다.
 */
function restoredStage(savedStage, mineStage, baseStage) {
  const raised = mineStage !== baseStage
    && window.FOMS_STAGE_OVERRIDE.classifyMove(savedStage, mineStage) === "advance";
  return raised ? mineStage : savedStage || mineStage || "";
}

/** 새 주문: 쓰다 만 초안이 있으면 안내한다. 안내했으면 true 로 끝나는 약속을 돌려준다. */
export function offerAddDraft() {
  if (!isAddDraftMode()) return Promise.resolve(false);
  // 서버 draft 우선(교차기기/내구).
  return fetch(GET_DRAFT_URL + "?draft_token=" + encodeURIComponent(draftToken()), {
    credentials: "same-origin",
  })
    .then(function (res) {
      return res.json();
    })
    .then(function (data) {
      const draft = data && data.success && data.draft;
      // 답하기 전에 이 화면에서 쓰기 시작한 초안은 지금 쓰는 글이라 안내하지 않는다.
      if (draft && draft.has_content && draft.order_id !== window.ORDER_ID) {
        // 브라우저에는 대개 그 초안의 사본이 남아 있다. 사본은 치우고, 서버에 못 간 글만 기다리게 둔다 — 다른 글이거나,
        // 연결이 끊긴 동안 그 초안에 더 쓴 글(newer)이다.
        const isCopy = function (snap) {
          return snap.order_id === draft.order_id || snap.payload.draft_token === draft.draft_token;
        };
        collectWaiting(function (snap) {
          return hasMeaningfulContent(snap.payload) && (!isCopy(snap) || snap.ts > draft.updated_at_ms);
        });
        const newer = _waiting.filter(isCopy)[0];
        showRestoreBanner("server", {
          order_id: draft.order_id,
          newer: newer,
          timeText: relTime(newer ? newer.ts : draft.updated_at_ms || draft.updated_at),
        });
        return true;
      }
      return offerLocalDrafts(); // 서버 draft 없음 → localStorage 폴백.
    })
    .catch(offerLocalDrafts);
}

/** 새 주문: 서버에 못 간 작업본이 이 브라우저에 있으면 안내한다. */
function offerLocalDrafts() {
  collectWaiting(function (snap) { return hasMeaningfulContent(snap.payload); });
  return offerWaiting();
}

/**
 * 옛 화면이 남긴, 믿을 수 없는 작업본인가. 옛 화면은 단가 묶음이 붙는 주문이면 열어 보기만 해도 작업본을
 * 남겼다. 그사이 다른 직원이 주문을 고쳤으면 진짜로 고치던 내용인지 구별할 수 없고, 이어쓰면 다른 직원이
 * 고친 내용이 되돌아가므로 버린다.
 */
function isOldFalseEditSnap(snap) {
  return snap.format !== EDIT_SNAP_FORMAT && hasItemPricing(snap.payload);
}

/**
 * 편집 모드: 저장하지 않고 나간 작업본이 있으면 안내한다. 지난번에 답을 안 한 것도 함께 본다.
 */
export function maybeOfferEditRestore() {
  if (!isEditMode()) return;
  if (!_editBaselineJson) captureEditBaseline();
  collectWaiting(function (snap) { return !isOldFalseEditSnap(snap) && isEditPayloadDirty(snap.payload); });
  offerWaiting();
}
