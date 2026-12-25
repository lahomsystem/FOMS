/** 보내기 전에 미리 보는 창을 채운다. */
import { draftKey, errorCode, flushDraft, readBody, state } from './server';
import { ENDPOINTS, reasonLabel, renderTrace } from './trace';

/**
 * 버튼 아래 상태 한 줄을 갱신한다.
 * @param {string} text 표시 문구(빈 문자열이면 지움).
 * @param {boolean} [isError] 오류 색 적용 여부.
 * @returns {void}
 */
export function setStatus(text, isError) {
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
export function toggleSheet(open) {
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
export function lockButtons(locked) {
  state.busy = !!locked;
  document.querySelectorAll("[data-wizard-send]").forEach(function (btn) {
    btn.disabled = !!locked;
  });
  const confirmBtn = document.getElementById("foms-wizard-send-confirm");
  if (confirmBtn) {
    confirmBtn.disabled = !!locked || !state.sendable;
  }
}

/**
 * 발송은 끝났는데 등록이 남았다는 것을 화면과 wizard.js 에 알린다.
 *
 * 초안 발송 버튼은 설계상 주문을 만들지 않는다(설계 D1). 그래서 "발송 완료" 만 보고
 * 나가면 입력한 내용이 초안으로만 남고 주문은 존재하지 않는다 — 실제로 그렇게 유실됐다.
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
 * 잠그지 않으면 등록 → PUSH → 화면 이동(1.2초) 사이에 [주문 등록] 이 그대로 눌려
 * 같은 주문이 하나 더 생겼다(2026-10-20~22 운영 4쌍). 알림톡을 먼저 보냈으면
 * 그 단추가 "등록하세요" 강조까지 달고 있어 더 눌리기 쉬웠다.
 * @param {boolean} locked 잠금 여부.
 * @returns {void}
 */
export function lockSubmitButton(locked) {
  const next = document.getElementById("foms-wizard-next");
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
 * 미리보기 응답으로 시트를 채운다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {Object} data 미리보기 `data` 객체.
 * @returns {void}
 */
function fillSheet(kind, data) {
  const title = document.getElementById("foms-wizard-send-sheet-title");
  const preview = document.getElementById("foms-wizard-send-sheet-preview");
  const notice = document.getElementById("foms-wizard-send-sheet-notice");
  const meta = document.getElementById("foms-wizard-send-sheet-meta");
  const noteWrap = document.getElementById("foms-wizard-send-sheet-note-wrap");
  const noteInput = document.getElementById("foms-wizard-send-sheet-note");

  if (title) {
    title.textContent = ENDPOINTS[kind].title + " 발송 확인";
  }
  if (preview) {
    preview.textContent = data.text || "";
  }

  let blocked = "";
  if (data.configured === false) {
    blocked = "서버 미설정 — 관리자에게 발송 설정을 요청해주세요.";
  } else if (kind === "alimtalk" && data.eligible === false) {
    blocked = "발송 불가 — " + reasonLabel(data.ineligible_reason);
  } else if (!data.text) {
    blocked = "발송 불가 — 보낼 본문이 비어 있습니다.";
  }

  const last = data.last || null;
  renderTrace(kind, last);
  state.resend = !!(last && (last.sent_at || last.error));

  const metaParts = [];
  if (kind === "channel") {
    metaParts.push("첨부 " + (parseInt(data.files_count, 10) || 0) + "건");
    metaParts.push("확인하면 주문을 먼저 등록하고 보냅니다");
  }
  if (!blocked && state.resend) {
    metaParts.push("이미 발송 이력이 있습니다. 확인하면 다시 발송됩니다.");
  }
  if (meta) {
    meta.textContent = metaParts.join(" · ");
    meta.hidden = metaParts.length === 0;
  }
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

  state.sendable = !blocked;
  showRegisterOnly(kind === "channel" && !!blocked);
  const confirmBtn = document.getElementById("foms-wizard-send-confirm");
  if (confirmBtn) {
    confirmBtn.disabled = !state.sendable;
    confirmBtn.textContent = kind === "channel" ? "등록하고 보내기" : "발송";
  }
}

/**
 * "PUSH 없이 주문만 등록" 비상 버튼을 보이거나 숨긴다(영역·시트 두 곳).
 *
 * 실측 PUSH 를 못 보낼 때(채널톡 미설정·본문 없음·미리보기 실패)만 연다. 채널톡 PUSH 는 백업이고
 * 정본은 ERP 주문이라 PUSH 가 막혀도 등록은 할 수 있어야 한다(2026-10-27 사용자).
 * @param {boolean} show 보일지.
 * @returns {void}
 */
function showRegisterOnly(show) {
  document.querySelectorAll("[data-wizard-register-only]").forEach(function (btn) {
    btn.hidden = !show;
  });
}

/**
 * 버튼 진입점 — flush → 미리보기 → 시트.
 * @param {string} kind "alimtalk" | "channel".
 * @returns {Promise<void>}
 */
export function openPreview(kind) {
  const conf = ENDPOINTS[kind];
  const key = draftKey();
  if (!conf || !key) {
    setStatus(reasonLabel("draft_not_found"), true);
    return Promise.resolve();
  }
  lockButtons(true);
  setStatus("임시 저장 중…");
  return flushDraft()
    .then(function (ok) {
      if (!ok) {
        setStatus(reasonLabel("draft_flush_failed"), true);
        showRegisterOnly(kind === "channel");
        return null;
      }
      setStatus("미리보기 불러오는 중…");
      return fetch(conf.preview + "?draft_key=" + encodeURIComponent(key), {
        credentials: "same-origin",
      }).then(readBody);
    })
    .then(function (result) {
      if (!result) {
        return;
      }
      const body = result.body;
      if (!body || body.success !== true || !body.data) {
        setStatus("미리보기 실패 · " + reasonLabel(errorCode(result.status, body)), true);
        showRegisterOnly(kind === "channel");
        return;
      }
      setStatus("");
      state.kind = kind;
      fillSheet(kind, body.data);
      toggleSheet(true);
    })
    .catch(function () {
      setStatus("미리보기 실패 · " + reasonLabel("network"), true);
      showRegisterOnly(kind === "channel");
    })
    .then(function () {
      lockButtons(false);
    });
}
