/** 이 기기에 남긴 저장본을 읽고 지운다. */
import { collectPayload, draftToken, hasMeaningfulContent } from './collect';
import { showIndicator } from './restore';
import { _loading, _suspended, isEditPayloadDirty } from './save';

const LS_KEY_PREFIX = "foms:erp-add-autosave:v1";
const LEGACY_LS_KEY = LS_KEY_PREFIX;

// 편집 작업본의 형식 번호. 번호가 없으면 2026-12-24 전 화면이 남긴 작업본이다(isOldFalseEditSnap).
export const EDIT_SNAP_FORMAT = 2;
// 답을 기다리는 작업본은 새것부터 이만큼만 둔다.
export const MAX_WAITING_SNAPS = 3;

/** 공유 PC에서 logout 후 타 사용자 PII 노출 방지: user id별 localStorage 키. */
function resolveCurrentUserId() {
  const cfg = document.getElementById("erp-order-config");
  if (!cfg) return "";
  const raw = (cfg.getAttribute("data-current-user-id") || "").trim();
  return raw && /^\d+$/.test(raw) ? raw : "";
}

function localStorageKey() {
  const uid = resolveCurrentUserId();
  return uid ? LS_KEY_PREFIX + ":u" + uid : LS_KEY_PREFIX + ":anon";
}

export function purgeLegacyLocalStorage() {
  try {
    localStorage.removeItem(LEGACY_LS_KEY);
  } catch (e) {}
}

export function isAddDraftMode() {
  // add_order ERP 탭(신규 draft)에서만 true.
  return (
    typeof window.isErpOrderDraftMode === "function" &&
    window.isErpOrderDraftMode() &&
    window.ERP_ORDER_ENABLED
  );
}

// ── edit 모드(저장된 주문 편집) ────────────────────────────────────
// 저장된 주문을 불러와 편집할 때도 작업분을 잃지 않게 한다. 단 라이브 주문에
// 키 입력마다 PUT하면 미완성 데이터가 대시보드에 반영되고 단계전환/이벤트가
// 오발생하므로, 편집 자동저장은 localStorage 작업본(working copy)으로만 보존하고
// 재진입 시 복원 배너로 되살린다. 실제 주문 반영은 '저장'(명시 PUT)이 담당한다.
export function resolvedEditOrderId() {
  const id = parseInt(String(window.ORDER_ID || "0"), 10) || 0;
  if (id > 0) return id;
  const card = document.querySelector(".card[data-erp-order-id]");
  if (card) {
    const v = parseInt(card.getAttribute("data-erp-order-id") || "0", 10) || 0;
    if (v > 0) return v;
  }
  return 0;
}

export function isEditMode() {
  return (
    !!window.ERP_ORDER_ENABLED &&
    typeof window.isErpOrderDraftMode === "function" &&
    !window.isErpOrderDraftMode() &&
    resolvedEditOrderId() > 0
  );
}

function editLocalStorageKey() {
  const uid = resolveCurrentUserId();
  return LS_KEY_PREFIX + ":edit:" + (uid ? "u" + uid : "anon") + ":o" + resolvedEditOrderId();
}

/** 이 화면이 고치는 내용을 적는 자리. 새 주문은 사용자마다 하나, 저장된 주문은 주문마다 하나다. */
export function workStorageKey() {
  return isEditMode() ? editLocalStorageKey() : localStorageKey();
}

export function waitingStorageKey() {
  return workStorageKey() + ":waiting";
}

export function readJson(key) {
  try {
    return JSON.parse(localStorage.getItem(key) || "null");
  } catch (e) {
    return null;
  }
}

export function removeKey(key) {
  try {
    localStorage.removeItem(key);
  } catch (e) {}
}

/**
 * 이 화면이 적은 작업본인가. 작업본에는 화면을 열 때마다 새로 짓는 표식(draft_token)이 함께 적힌다.
 * 아니면 남의 것(지난번 · 다른 창)이라, 답을 받기 전에는 지우지 않는다.
 */
export function isMine(snap) {
  return !!(snap && snap.payload) && snap.payload.draft_token === draftToken();
}

/** 이 화면이 적어 둔 편집 작업본을 지운다. */
export function clearEditLocal() {
  if (isMine(readJson(editLocalStorageKey()))) removeKey(editLocalStorageKey());
}

/** 답을 기다리는 작업본을 브라우저에 적는다. 적었으면 true. */
export function writeWaiting(snaps) {
  if (!snaps.length) {
    removeKey(waitingStorageKey());
    return true;
  }
  try {
    localStorage.setItem(waitingStorageKey(), JSON.stringify(snaps));
    return true;
  } catch (e) {
    return false;
  }
}

export function saveEditLocal() {
  if (_suspended) return;
  if (!isEditMode()) return;
  const payload = collectPayload();
  if (!isEditPayloadDirty(payload)) {
    clearEditLocal();
    return;
  }
  try {
    const snap = {
      format: EDIT_SNAP_FORMAT,
      ts: Date.now(),
      order_id: resolvedEditOrderId(),
      edit: true,
      // 어느 버전의 주문을 보고 고쳤는지. 이어쓰기를 누르면 이 번호로 저장한다(showRestoreBanner).
      base_version: window.__erpLastMutationVersion,
      // 그때 서버 단계. 작업본의 단계와 같으면 단계는 안 건드린 것이다(restoredStage).
      base_stage: ((window.__erpLastStructuredData || {}).workflow || {}).stage,
      payload: payload,
    };
    localStorage.setItem(editLocalStorageKey(), JSON.stringify(snap));
    showIndicator("✓ 자동저장됨");
  } catch (e) {
    /* quota/iOS purge: 편집 복구는 best-effort */
  }
}

// ── localStorage 계층 ──────────────────────────────────────────────
export function saveLocal() {
  if (_suspended || _loading) return;
  try {
    const payload = collectPayload();
    if (!hasMeaningfulContent(payload)) {
      // 빈 폼이면 이 화면이 적은 것을 지운다(이미 비웠으면 복원 배너 안 뜨게). 답을 안 한 안내의 작업본은 남긴다.
      if (isMine(readLocal())) clearLocal();
      return;
    }
    const snap = {
      ts: Date.now(),
      order_id: window.ORDER_ID || 0,
      payload: payload,
    };
    localStorage.setItem(localStorageKey(), JSON.stringify(snap));
  } catch (e) {
    /* quota/iOS purge 등은 서버 계층이 커버 */
  }
}

export function readLocal() {
  try {
    const raw = localStorage.getItem(localStorageKey());
    if (!raw) return null;
    const snap = JSON.parse(raw);
    return snap && snap.payload ? snap : null;
  } catch (e) {
    return null;
  }
}

export function clearLocal() {
  try {
    localStorage.removeItem(localStorageKey());
  } catch (e) {}
}
