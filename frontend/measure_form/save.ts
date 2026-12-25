/** 고친 것을 저장한다. 다른 사람이 먼저 고쳤으면 알린다. */
import { recomputeTotals } from './amounts';
import { normalizedConstructionType } from './choices';
import { normalizeItemsForSave } from './order-values';
import { AUTOSAVE_DEBOUNCE_MS, formEl, isEditable, setStatus, showAutosaveBadge, state, structuredUrl } from './state';

function buildPayload() {
  recomputeTotals();
  normalizeItemsForSave();
  const payload = {
    structured_data: state.structured,
    structured_schema_version: state.schemaVersion || 1,
    notes: state.notes != null ? state.notes : "",
  };
  if (state.confidence != null) payload.structured_confidence = state.confidence;

  // top-level 컬럼: baseline 과 다를 때만 포함(키 부재=서버 보존, GET 원값 에코=안전).
  const b = state.topBaseline;
  const t = state.top;
  if (t.received_date !== b.received_date) payload.received_date = t.received_date;
  if (t.received_time !== b.received_time) payload.received_time = t.received_time;
  if (t.is_self_measurement !== b.is_self_measurement) payload.is_self_measurement = !!t.is_self_measurement;

  // is_regional / construction_type 쌍 계약: 하나라도 변경 시 둘 다 함께 포함.
  // 단, 지방 ON + 구분 미선택(무효 쌍)이면 생략(서버 400 방지) — 명시 저장은 사전 가드에서 차단.
  const regionalChanged = !!t.is_regional !== !!b.is_regional;
  const ctypeChanged = normalizedConstructionType() !== String(b.construction_type || "").trim();
  if (regionalChanged || ctypeChanged) {
    const validPair = !t.is_regional || (t.is_regional && normalizedConstructionType());
    if (validPair) {
      payload.is_regional = !!t.is_regional;
      payload.construction_type = t.is_regional ? normalizedConstructionType() : "";
    }
  }
  return payload;
}

export function scheduleAutosave() {
  if (!state) return;
  state.dirty = true;
  window.clearTimeout(state.saveTimer);
  if (state.conflict) return; // 부딪힌 동안은 자동 저장을 멈추고 띠에서 고르게 한다.
  state.saveTimer = window.setTimeout(function () {
    saveNow({ explicit: false });
  }, AUTOSAVE_DEBOUNCE_MS);
  setStatus("변경됨", "");
}

// 판 번호를 맞추는 단 하나의 길. 순서가 뒤바뀌어 돌아온 옛 번호로 덮지 않도록
// 지금 가진 번호보다 클 때만 바꾼다(force: [내 입력으로 저장] 때만 받은 값 그대로).
function applyVersion(ver, force) {
  if (!state || typeof ver !== "number") return;
  if (force || typeof state.mutationVersion !== "number" || ver > state.mutationVersion) {
    state.mutationVersion = ver;
  }
}

// setVersion: 저장 응답에 새 판 번호가 없을 때(또는 [내 입력으로 저장] 직전) 서버의 최신 번호로 맞춘다.
function refreshBaseline(orderId, setVersion, force) {
  return fetch(structuredUrl(orderId), { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (data) {
      if (data && data.success && state && state.orderId === orderId) {
        if (setVersion) applyVersion(data.mutation_version, force);
        // top-level baseline 재동기화(서버가 정규화한 값 반영 → 다음 저장 clobber 방지).
        state.topBaseline = {
          received_date: data.received_date || "",
          received_time: data.received_time || "",
          is_self_measurement: !!data.is_self_measurement,
          is_regional: !!data.is_regional,
          construction_type: data.construction_type || "",
        };
        state.top = {
          received_date: state.top.received_date,
          received_time: state.top.received_time,
          is_self_measurement: state.top.is_self_measurement,
          is_regional: state.top.is_regional,
          construction_type: state.top.construction_type,
        };
      }
    })
    .catch(function () {});
}

function putStructured(orderId, payload) {
  // 자동 · 임시 · 직접 저장이 모두 이 한 곳을 지난다 — 판 번호를 If-Match 로 싣는다.
  const headers = { "Content-Type": "application/json" };
  if (state && typeof state.mutationVersion === "number") headers["If-Match"] = String(state.mutationVersion);
  return fetch(structuredUrl(orderId), {
    method: "PUT",
    credentials: "same-origin",
    headers: headers,
    body: JSON.stringify(payload),
  }).then(function (res) {
    return res.json().then(function (data) {
      return { ok: res.ok, status: res.status, data: data };
    });
  });
}

export function showConflictBanner() {
  const form = formEl();
  const banner = form ? form.querySelector("[data-tmf-banner]") : null;
  if (banner) banner.hidden = false;
  if (state) {
    state.conflict = true;
    window.clearTimeout(state.saveTimer);
  }
  setStatus("충돌 — 저장 중단", "conflict");
}

// 판 번호 충돌 응답(409 번호 불일치 · 428 번호 없음).
function isVersionConflict(result) {
  return !!result && (result.status === 409 || result.status === 428);
}

// 오래된 번호를 들고 있던 자기 행동(PUSH 발송 등) 뒤 번호를 서버 최신으로 맞춘다.
export function syncVersion(orderId) {
  if (state && state.orderId === orderId && !state.conflict) refreshBaseline(orderId, true);
}

// 저장 성공 여부로 resolve 되는 Promise 를 반환한다(실측 완료가 "저장 성공 후에만 승인 호출"
// 을 체이닝하는 데 사용 — 실패 시 승인 금지).
export function saveNow(opts) {
  opts = opts || {};
  if (!state || !isEditable()) return Promise.resolve(false);
  const explicit = !!opts.explicit;
  const isDraft = !!opts.draft;

  // 지방 ON + 구분 미선택 → 명시 저장/실측완료 차단(서버 쌍 400 방지, PC 미러).
  if (explicit && state.top.is_regional && !normalizedConstructionType()) {
    setStatus("지방주문 구분(하우드/협력사)을 선택해주세요.", "error");
    const ctypeSel = formEl() ? formEl().querySelector('[data-tmf-field="construction_type"]') : null;
    if (ctypeSel && typeof ctypeSel.focus === "function") ctypeSel.focus();
    return Promise.resolve(false);
  }

  if (state.conflict) {
    showConflictBanner();
    return Promise.resolve(false);
  }
  if (state.saving) {
    state.pendingSave = true;
    return Promise.resolve(false);
  }
  window.clearTimeout(state.saveTimer);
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
      if (result == null) return;
      if (!state || state.orderId !== orderId) return;
      if (result.data && result.data.success) {
        saved = true;
        state.dirty = false;
        setStatus(isDraft ? "임시 저장됨" : "저장됨", "saved");
        showAutosaveBadge((isDraft || !explicit ? "자동저장됨" : "저장됨") + " · 방금");
        // 저장 응답의 새 번호로 맞춘다(없으면 다시 읽어 맞춤) — 안 맞추면 다음 저장이 409 가 된다.
        const newVer = result.data.mutation_version;
        applyVersion(newVer, false);
        refreshBaseline(orderId, typeof newVer !== "number");
        // ORDER-REASON-00: 금액·일정이 바뀐 저장이면 서버가 표시해서 보낸다. 태블릿은
        // 현장에서 한 손으로 쓰는 화면이라 모달이 아니라 배너(1탭)로 받는다. 임시/자동
        // 저장은 아직 값을 만지는 중이므로 묻지 않는다(explicit 저장만).
        if (explicit && !isDraft
            && result.data.change_reason_required === true && result.data.change_set) {
          const reasonDetail = {
            orderId: orderId, changeSet: result.data.change_set, mode: "inline",
          };
          if (window.FomsChangeReason && typeof window.FomsChangeReason.prompt === "function") {
            window.FomsChangeReason.prompt(reasonDetail);
          } else {
            document.dispatchEvent(new CustomEvent("foms:change-reason-required",
                                                   { detail: reasonDetail }));
          }
        }
      } else if (isVersionConflict(result)) {
        showConflictBanner(); // 입력(state)은 그대로 둔다. 고르는 것은 띠 단추.
      } else {
        const msg = (result.data && result.data.message) || "저장 실패";
        setStatus(msg, "error");
      }
    })
    .catch(function () {
      setStatus("네트워크 오류 — 저장 실패", "error");
    })
    .then(function () {
      if (state && state.orderId === orderId) {
        state.saving = false;
        if (state.pendingSave) {
          state.pendingSave = false;
          saveNow({ explicit: false });
        }
      }
      return saved;
    });
}

export function flushPending() {
  if (state && state.dirty && !state.saving && isEditable()) {
    saveNow({ explicit: false });
  }
}

// 입력이 저장되지 못한 채 부딪힌 상태인지(옮기거나 새로 불러오면 입력이 사라진다).
export function hasUnsavedConflict() {
  return !!(state && state.conflict && state.dirty);
}

function requestSave() {
  if (!state) return;
  saveNow({ explicit: true });
}

function requestDraft() {
  if (!state) return;
  // 기존 주문(비-draft) 편집이라 신규주문 draft_token 플로우는 부적합. "임시 저장"은 진행분을
  // 즉시(비-충돌게이트, last-write-wins) 저장한다 — 자동저장과 같은 경로, 사용자 트리거 라벨만 다름.
  saveNow({ explicit: false, draft: true });
}
