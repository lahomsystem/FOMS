/** 고친 것을 저장한다. 다른 사람이 먼저 고쳤으면 알린다. */
import { ask } from '../shell/hub';
import { recomputeTotals } from './amounts';
import { normalizedConstructionType } from './choices';
import { topFieldsOf } from './load';
import type { OrderDoc, TopFields } from './model';
import { normalizeItemsForSave } from './order-values';
import { AUTOSAVE_DEBOUNCE_MS, formEl, isEditable, setStatus, showAutosaveBadge, state, structuredUrl } from './state';

/** 저장할 때 보내는 것. 문서 밖의 칸은 바뀐 것만 넣는다. */
interface SavePayload extends Partial<TopFields> {
  structured_data: OrderDoc;
  structured_schema_version: number;
  notes: string;
  structured_confidence?: unknown;
}

interface SaveOptions {
  /** 직원이 [저장]을 눌렀거나, 보내기 · 완료 전에 하는 저장. */
  explicit?: boolean;
  /** [임시 저장]. */
  draft?: boolean;
}

/** 서버의 답. 빈 답이 올 수도 있다. */
type SaveAnswer = {
  success?: boolean;
  message?: string;
  mutation_version?: unknown;
  change_reason_required?: boolean;
  change_set?: unknown;
} | null;

interface SaveResult {
  ok: boolean;
  status: number;
  data: SaveAnswer;
}

interface ReasonScript {
  prompt?: (detail: object) => unknown;
}

/** 지방 주문 여부와 시공 구분은 짝이라, 하나만 바뀌어도 둘 다 보낸다. */
function addRegionalPair(payload: SavePayload): void {
  const b = state.topBaseline;
  const t = state.top;
  const ctype = normalizedConstructionType();
  const regionalChanged = !!t.is_regional !== !!b.is_regional;
  const ctypeChanged = ctype !== String(b.construction_type || "").trim();
  if (!regionalChanged && !ctypeChanged) return;
  // 지방 주문인데 구분을 아직 고르지 않았으면 서버가 저장을 거절하므로 둘 다 뺀다.
  if (t.is_regional && !ctype) return;
  payload.is_regional = !!t.is_regional;
  payload.construction_type = t.is_regional ? ctype : "";
}

function buildPayload(): SavePayload {
  recomputeTotals();
  normalizeItemsForSave();
  const payload: SavePayload = {
    structured_data: state.structured,
    structured_schema_version: state.schemaVersion || 1,
    notes: state.notes != null ? state.notes : "",
  };
  if (state.confidence != null) payload.structured_confidence = state.confidence;

  // 문서 밖의 칸은 처음 값과 다를 때만 넣는다. 보내지 않은 칸은 서버에 있던 값이 그대로 남는다.
  const b = state.topBaseline;
  const t = state.top;
  if (t.received_date !== b.received_date) payload.received_date = t.received_date;
  if (t.received_time !== b.received_time) payload.received_time = t.received_time;
  if (t.is_self_measurement !== b.is_self_measurement) payload.is_self_measurement = !!t.is_self_measurement;
  addRegionalPair(payload);
  return payload;
}

/** 저장을 예약해 둔 것이 있으면 없앤다. */
function cancelTimer(): void {
  window.clearTimeout(state.saveTimer ?? undefined);
}

export function scheduleAutosave(): void {
  if (!state) return;
  state.dirty = true;
  cancelTimer();
  if (state.conflict) return; // 부딪힌 동안은 자동 저장을 멈추고 띠에서 고르게 한다.
  state.saveTimer = window.setTimeout(function () {
    saveNow({ explicit: false });
  }, AUTOSAVE_DEBOUNCE_MS);
  setStatus("변경됨", "");
}

// 판 번호는 여기서만 바꾼다. 늦게 온 옛 번호가 새 번호를 덮지 않도록
// 지금 가진 번호보다 클 때만 바꾼다(force: [내 입력으로 저장] 때만 받은 값 그대로).
function applyVersion(ver: unknown, force?: boolean): void {
  if (!state || typeof ver !== "number") return;
  if (force || typeof state.mutationVersion !== "number" || ver > state.mutationVersion) {
    state.mutationVersion = ver;
  }
}

// setVersion: 저장 응답에 새 판 번호가 없을 때(또는 [내 입력으로 저장] 직전) 서버의 최신 번호로 맞춘다.
export function refreshBaseline(orderId: string, setVersion?: boolean, force?: boolean): Promise<void> {
  return fetch(structuredUrl(orderId), { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (data: (Partial<TopFields> & { success?: boolean; mutation_version?: unknown }) | null) {
      if (data && data.success && state && state.orderId === orderId) {
        if (setVersion) applyVersion(data.mutation_version, force);
        // 서버가 다듬어 저장한 값을 처음 값으로 삼는다. 그래야 다음 저장이 바뀌지 않은 칸을 보내지 않는다.
        state.topBaseline = topFieldsOf(data);
        state.top = { ...state.top };
      }
    })
    .catch(function () {
      // 저장은 이미 끝났다. 번호를 못 맞췄으면 다음 저장 때 서버가 충돌로 알려 준다.
    });
}

function putStructured(orderId: string, payload: SavePayload): Promise<SaveResult> {
  // 자동 · 임시 · 직접 저장이 모두 이 한 곳을 지난다 — 판 번호를 If-Match 로 싣는다.
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (state && typeof state.mutationVersion === "number") headers["If-Match"] = String(state.mutationVersion);
  return fetch(structuredUrl(orderId), {
    method: "PUT",
    credentials: "same-origin",
    headers: headers,
    body: JSON.stringify(payload),
  }).then(function (res) {
    return res.json().then(function (data: SaveAnswer) {
      return { ok: res.ok, status: res.status, data: data };
    });
  });
}

export function showConflictBanner(): void {
  const form = formEl();
  const banner = form ? form.querySelector<HTMLElement>("[data-tmf-banner]") : null;
  if (banner) banner.hidden = false;
  if (state) {
    state.conflict = true;
    cancelTimer();
  }
  setStatus("충돌 — 저장 중단", "conflict");
}

// 판 번호 충돌 응답(409 번호 불일치 · 428 번호 없음).
function isVersionConflict(result: SaveResult): boolean {
  return !!result && (result.status === 409 || result.status === 428);
}

// 채널톡 보내기처럼 이 화면이 한 일로 서버의 번호가 올라갔을 때 최신 번호로 맞춘다.
export function syncVersion(orderId: string): void {
  if (state && state.orderId === orderId && !state.conflict) refreshBaseline(orderId, true);
}

/** 지방 주문인데 시공 구분을 고르지 않았으면 알리고 그 칸으로 데려간다. */
function isMissingConstructionType(): boolean {
  if (!state.top.is_regional || normalizedConstructionType()) return false;
  setStatus("지방주문 구분(하우드/협력사)을 선택해주세요.", "error");
  const form = formEl();
  const ctypeSel = form ? form.querySelector<HTMLElement>('[data-tmf-field="construction_type"]') : null;
  if (ctypeSel && typeof ctypeSel.focus === "function") ctypeSel.focus();
  return true;
}

/** 지금 저장을 보내면 안 되는가. 이미 저장하는 중이면, 끝난 뒤 한 번 더 저장하게 적어 둔다. */
function isHeldBack(explicit: boolean): boolean {
  if (explicit && isMissingConstructionType()) return true;
  if (state.conflict) {
    showConflictBanner();
    return true;
  }
  if (state.saving) {
    state.pendingSave = true;
    return true;
  }
  return false;
}

/** 금액이나 일정이 바뀌면 서버가 까닭을 받으라고 알려 준다. 한 손으로 쓰는 화면이라 창 대신 한 번에 누르는 띠로 묻는다. */
function askChangeReason(orderId: string, answer: SaveAnswer): void {
  if (!answer || answer.change_reason_required !== true || !answer.change_set) return;
  const reasonDetail = { orderId: orderId, changeSet: answer.change_set, mode: "inline" };
  const script = ask<ReasonScript>("FomsChangeReason");
  if (script && typeof script.prompt === "function") {
    script.prompt(reasonDetail);
  } else {
    document.dispatchEvent(new CustomEvent("foms:change-reason-required", { detail: reasonDetail }));
  }
}

function showSaved(orderId: string, answer: SaveAnswer, explicit: boolean, isDraft: boolean): void {
  state.dirty = false;
  setStatus(isDraft ? "임시 저장됨" : "저장됨", "saved");
  showAutosaveBadge((isDraft || !explicit ? "자동저장됨" : "저장됨") + " · 방금");
  // 저장 응답의 새 번호로 맞춘다(없으면 다시 읽어 맞춤) — 안 맞추면 다음 저장이 409 가 된다.
  const newVer = answer ? answer.mutation_version : undefined;
  applyVersion(newVer, false);
  refreshBaseline(orderId, typeof newVer !== "number");
  // 자동 · 임시 저장은 아직 값을 고치는 중이라 까닭을 묻지 않는다.
  if (explicit && !isDraft) askChangeReason(orderId, answer);
}

function showNotSaved(result: SaveResult): void {
  if (isVersionConflict(result)) {
    showConflictBanner(); // 입력(state)은 그대로 둔다. 고르는 것은 띠 단추.
    return;
  }
  setStatus((result.data && result.data.message) || "저장 실패", "error");
}

/** 저장하는 동안 또 저장하라고 했으면 이어서 한 번 더 저장한다. */
function finishSave(orderId: string): void {
  if (!state || state.orderId !== orderId) return;
  state.saving = false;
  if (!state.pendingSave) return;
  state.pendingSave = false;
  saveNow({ explicit: false });
}

/** 저장했는지를 돌려준다. 실측 완료와 보내기는 참일 때만 다음 일을 한다. */
export function saveNow(opts: SaveOptions = {}): Promise<boolean> {
  if (!state || !isEditable()) return Promise.resolve(false);
  const explicit = !!opts.explicit;
  const isDraft = !!opts.draft;
  if (isHeldBack(explicit)) return Promise.resolve(false);

  cancelTimer();
  const orderId = state.orderId;
  let saved = false;
  state.saving = true;
  setStatus(isDraft ? "임시 저장 중…" : "저장 중…", "saving");

  // 남이 먼저 고쳤는지는 서버가 판 번호(If-Match)로 가린다 — 여기서 따로 견주지 않는다.
  return Promise.resolve()
    .then(function () {
      return putStructured(orderId, buildPayload());
    })
    .then(function (result) {
      if (!state || state.orderId !== orderId) return;
      saved = !!(result.data && result.data.success);
      if (saved) showSaved(orderId, result.data, explicit, isDraft);
      else showNotSaved(result);
    })
    .catch(function () {
      setStatus("네트워크 오류 — 저장 실패", "error");
    })
    .then(function () {
      finishSave(orderId);
      return saved;
    });
}

export function flushPending(): void {
  if (state && state.dirty && !state.saving && isEditable()) {
    saveNow({ explicit: false });
  }
}

// 입력이 저장되지 못한 채 부딪힌 상태인지(옮기거나 새로 불러오면 입력이 사라진다).
export function hasUnsavedConflict(): boolean {
  return !!(state && state.conflict && state.dirty);
}

export function requestSave(): void {
  if (!state) return;
  saveNow({ explicit: true });
}

/** 지금까지 적은 것을 바로 저장한다. 자동 저장과 같은 길이고 보이는 글만 다르다. */
export function requestDraft(): void {
  if (!state) return;
  saveNow({ explicit: false, draft: true });
}

/** 다른 앱으로 가거나, 창을 닫거나, 다른 화면으로 옮기면 아직 저장하지 않은 것을 바로 보낸다. */
export function startSaving(leaving: AbortSignal): void {
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") flushPending();
  }, { signal: leaving });
  window.addEventListener("pagehide", flushPending, { signal: leaving });
  leaving.addEventListener("abort", flushPending, { once: true });
}
