/** 보내기 전에 미리 보는 창을 채운다. */
import { draftKey, errorCode, flushDraft, readBody, state, type Answer, type ReplyData } from './server';
import { ENDPOINTS, reasonLabel, renderTrace } from './trace';

/**
 * 버튼 아래 상태 한 줄을 갱신한다.
 * @param {string} text 표시 문구(빈 문자열이면 지움).
 * @param {boolean} [isError] 오류 색 적용 여부.
 * @returns {void}
 */
export function setStatus(text: string, isError?: boolean): void {
  const el = document.getElementById("foms-wizard-send-status");
  if (!el) {
    return;
  }
  el.textContent = text || "";
  el.classList.toggle("is-error", !!isError);
}

/**
 * 확인 시트를 연다/닫는다.
 * @param {boolean} open 열림 여부.
 * @returns {void}
 */
export function toggleSheet(open: boolean): void {
  const sheet = document.getElementById("foms-wizard-send-sheet");
  if (!sheet) {
    return;
  }
  sheet.classList.toggle("is-open", !!open);
  if (!open) {
    state.kind = null;
    state.sendable = false;
    state.resend = false;
  }
}

/**
 * 버튼 잠금 상태를 일괄 적용한다(중복 클릭·중복 발송 방지).
 * @param {boolean} locked 잠금 여부.
 * @returns {void}
 */
export function lockButtons(locked: boolean): void {
  state.busy = !!locked;
  document.querySelectorAll<HTMLButtonElement>("[data-wizard-send]").forEach(function (btn) {
    btn.disabled = !!locked;
  });
  const confirmBtn = document.querySelector<HTMLButtonElement>("#foms-wizard-send-confirm");
  if (confirmBtn) {
    confirmBtn.disabled = !!locked || !state.sendable;
  }
}

/**
 * 발송은 끝났는데 등록이 남았다는 것을 화면과 wizard.js 에 알린다.
 *
 * 초안 발송 버튼은 주문을 만들지 않는다. 그래서 "발송 완료" 만 보고 나가면
 * 입력한 내용이 초안으로만 남고 주문은 생기지 않는다.
 * @returns {void}
 */
export function markPendingSubmit() {
  state.sentPendingSubmit = true;
  const next = document.getElementById("foms-wizard-next");
  if (next) {
    next.classList.add("is-pending-submit");
  }
}

/**
 * "등록하고 실측 PUSH" 가 도는 동안 4단계 [주문 등록] 을 잠근다.
 *
 * 잠그지 않으면 등록, PUSH, 화면 이동(1.2초) 사이에 [주문 등록] 이 그대로 눌려 같은 주문이 하나 더
 * 생긴다. 알림톡을 먼저 보냈으면 그 단추가 "등록하세요" 강조까지 달고 있어 더 눌리기 쉽다.
 * @param {boolean} locked 잠금 여부.
 * @returns {void}
 */
export function lockSubmitButton(locked: boolean): void {
  const next = document.querySelector<HTMLButtonElement>("#foms-wizard-next");
  if (!next) {
    return;
  }
  next.disabled = !!locked;
  if (locked) {
    next.classList.remove("is-pending-submit");
  } else if (state.sentPendingSubmit) {
    next.classList.add("is-pending-submit");
  }
}

/**
 * 보낼 수 없는 까닭. 보낼 수 있으면 빈 문자열이다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {Object} data 미리보기 `data` 객체.
 * @returns {string} 화면 글.
 */
function blockedReason(kind: string, data: ReplyData): string {
  if (data.configured === false) {
    return "서버 미설정 — 관리자에게 발송 설정을 요청해주세요.";
  }
  if (kind === "alimtalk" && data.eligible === false) {
    return "발송 불가 — " + reasonLabel(data.ineligible_reason);
  }
  if (!data.text) {
    return "발송 불가 — 보낼 본문이 비어 있습니다.";
  }
  return "";
}

/**
 * 첨부 수와 다시 보내기 안내를 적는다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {Object} data 미리보기 `data` 객체.
 * @param {string} blocked 보낼 수 없는 까닭.
 * @returns {void}
 */
function fillMeta(kind: string, data: ReplyData, blocked: string): void {
  const meta = document.getElementById("foms-wizard-send-sheet-meta");
  const metaParts: string[] = [];
  if (kind === "channel") {
    metaParts.push("첨부 " + (parseInt(data.files_count as string, 10) || 0) + "건");
    metaParts.push("확인하면 주문을 먼저 등록하고 보냅니다");
  }
  if (!blocked && state.resend) {
    metaParts.push("이미 발송 이력이 있습니다. 확인하면 다시 발송됩니다.");
  }
  if (meta) {
    meta.textContent = metaParts.join(" · ");
    meta.hidden = metaParts.length === 0;
  }
}

/**
 * 못 보내는 안내와 변경 사유 칸을 맞춘다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {string} blocked 보낼 수 없는 까닭.
 * @returns {void}
 */
function fillNotice(kind: string, blocked: string): void {
  const notice = document.getElementById("foms-wizard-send-sheet-notice");
  const noteWrap = document.getElementById("foms-wizard-send-sheet-note-wrap");
  const noteInput = document.querySelector<HTMLInputElement>("#foms-wizard-send-sheet-note");
  if (notice) {
    notice.textContent = blocked;
    notice.hidden = !blocked;
  }
  if (noteWrap) {
    noteWrap.hidden = !(kind === "channel" && state.resend && !blocked);
  }
  if (noteInput && noteWrap && noteWrap.hidden) {
    noteInput.value = "";
  }
}

/**
 * 확인 단추의 글과 잠금을 맞춘다.
 * @param {string} kind "alimtalk" | "channel".
 * @returns {void}
 */
function fillConfirm(kind: string): void {
  const confirmBtn = document.querySelector<HTMLButtonElement>("#foms-wizard-send-confirm");
  if (confirmBtn) {
    confirmBtn.disabled = !state.sendable;
    confirmBtn.textContent = kind === "channel" ? "등록하고 보내기" : "발송";
  }
}

/**
 * 미리보기 응답으로 시트를 채운다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {Object} data 미리보기 `data` 객체.
 * @returns {void}
 */
function fillSheet(kind: string, data: ReplyData): void {
  const title = document.getElementById("foms-wizard-send-sheet-title");
  const preview = document.getElementById("foms-wizard-send-sheet-preview");
  if (title) {
    // openPreview 가 아는 종류만 넘긴다.
    title.textContent = ENDPOINTS[kind]!.title + " 발송 확인";
  }
  if (preview) {
    preview.textContent = data.text || "";
  }

  const blocked = blockedReason(kind, data);
  const last = data.last || null;
  renderTrace(kind, last);
  state.resend = !!(last && (last.sent_at || last.error));
  fillMeta(kind, data, blocked);
  fillNotice(kind, blocked);
  state.sendable = !blocked;
  showRegisterOnly(kind === "channel" && !!blocked);
  fillConfirm(kind);
}

/**
 * "PUSH 없이 주문만 등록" 비상 버튼을 보이거나 숨긴다(영역·시트 두 곳).
 *
 * 실측 PUSH 를 못 보낼 때(채널톡 미설정·본문 없음·미리보기 실패)만 연다. 채널톡 PUSH 는 덧붙는
 * 알림이고 주문 기록은 ERP 에 남는 것이라, PUSH 가 막혀도 등록은 할 수 있어야 한다.
 * @param {boolean} show 보일지.
 * @returns {void}
 */
function showRegisterOnly(show: boolean): void {
  document.querySelectorAll<HTMLElement>("[data-wizard-register-only]").forEach(function (btn) {
    btn.hidden = !show;
  });
}

/**
 * 미리보기를 못 했다고 알리고, 실측 PUSH 면 비상 등록 버튼을 연다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {string} text 화면 글.
 * @returns {void}
 */
function failPreview(kind: string, text: string): void {
  setStatus(text, true);
  showRegisterOnly(kind === "channel");
}

/**
 * 미리보기 답을 받아 시트를 연다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {Object|null} result 미리보기 답. 임시 저장에 실패했으면 null.
 * @returns {void}
 */
function showPreview(kind: string, result: Answer | null): void {
  if (!result) {
    return;
  }
  const body = result.body;
  if (!body || body.success !== true || !body.data) {
    failPreview(kind, "미리보기 실패 · " + reasonLabel(errorCode(result.status, body)));
    return;
  }
  setStatus("");
  state.kind = kind;
  fillSheet(kind, body.data);
  toggleSheet(true);
}

/**
 * 버튼 진입점 — flush → 미리보기 → 시트.
 * @param {string|null} kind "alimtalk" | "channel".
 * @returns {Promise<void>}
 */
export function openPreview(kind: string | null): Promise<void> {
  const conf = kind ? ENDPOINTS[kind] : undefined;
  const key = draftKey();
  if (!kind || !conf || !key) {
    setStatus(reasonLabel("draft_not_found"), true);
    return Promise.resolve();
  }
  lockButtons(true);
  setStatus("임시 저장 중…");
  return flushDraft()
    .then(function (ok) {
      if (!ok) {
        failPreview(kind, reasonLabel("draft_flush_failed"));
        return null;
      }
      setStatus("미리보기 불러오는 중…");
      return fetch(conf.preview + "?draft_key=" + encodeURIComponent(key), {
        credentials: "same-origin",
      }).then(readBody);
    })
    .then(function (result) {
      showPreview(kind, result);
    })
    .catch(function () {
      failPreview(kind, "미리보기 실패 · " + reasonLabel("network"));
    })
    .then(function () {
      lockButtons(false);
    });
}
