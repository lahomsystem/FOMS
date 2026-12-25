/** 주문을 등록하고 손님에게 안내를 보낸다. */
import { offer } from '../../shell/hub';
import { draftKey, errorCode, readBody, state } from './server';
import { lockButtons, lockSubmitButton, markPendingSubmit, openPreview, setStatus, toggleSheet } from './sheet';
import { ENDPOINTS, reasonLabel, renderTrace } from './trace';

// PUSH 가 실패했을 때 가는 주문 화면 주소. 재전송은 그 화면의 PUSH 가 맡는다.
const ORDER_EDIT_HREF_PREFIX = "/edit/";
// 등록하고 PUSH 가 다 성공하면 가는 곳(루트 data-exit-href 가 없을 때의 기본값).
const DASHBOARD_HREF = "/erp/dashboard";
const REDIRECT_DELAY_MS = 1200;

/**
 * 시트 확인 → 실제 발송 POST.
 * @returns {Promise<void>}
 */
function confirmSend() {
  if (state.kind === "channel") {
    return registerAndPush();
  }
  const kind = state.kind;
  const conf = kind ? ENDPOINTS[kind] : null;
  const key = draftKey();
  if (!conf || !key || !state.sendable) {
    return Promise.resolve();
  }
  const payload = { draft_key: key };
  const noteInput = document.getElementById("foms-wizard-send-sheet-note");
  const noteWrap = document.getElementById("foms-wizard-send-sheet-note-wrap");
  if (kind === "channel" && noteWrap && !noteWrap.hidden && noteInput && noteInput.value.trim()) {
    payload.change_note = noteInput.value.trim();
  }
  lockButtons(true);
  setStatus(conf.title + " 발송 중…");
  return fetch(conf.send, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
    .then(readBody)
    .then(function (result) {
      const body = result.body;
      const data = (body && body.data) || null;
      if (data && data.last) {
        renderTrace(kind, data.last);
      }
      if (body && body.success === true && data && data.sent) {
        if (!data.last) {
          renderTrace(kind, { sent_at: new Date().toISOString() });
        }
        setStatus(conf.title + " 발송 완료 — 아직 주문 등록 전입니다. 아래 등록 버튼을 눌러 주세요");
        markPendingSubmit();
        toggleSheet(false);
        return;
      }
      const label = reasonLabel(errorCode(result.status, body));
      setStatus(conf.title + " 발송 실패 · " + label, true);
      const notice = document.getElementById("foms-wizard-send-sheet-notice");
      if (notice) {
        notice.textContent = "발송 실패 — " + label;
        notice.hidden = false;
      }
    })
    .catch(function () {
      const label = reasonLabel("network");
      setStatus(conf.title + " 발송 실패 · " + label, true);
    })
    .then(function () {
      lockButtons(false);
    });
}

/**
 * 등록 실패 응답을 한 줄 문구로 바꾼다(빠진 칸 이름까지).
 * @param {Object|null} data 등록 응답 본문.
 * @returns {string} 사용자 문구.
 */
function submitErrorLabel(data) {
  if (data && data.error === "VALIDATION" && Array.isArray(data.fields) && data.fields.length) {
    return "빠진 칸이 있습니다: " + data.fields.join(", ");
  }
  return (data && data.error) || "주문 등록에 실패했습니다";
}

/**
 * 등록하고 PUSH 까지 끝났으므로 대시보드로 옮긴다(마법사 [주문 등록] 과 같은 곳).
 * 주문 수정 화면은 입력 화면처럼 보여 "아직 등록이 안 됐다" 로 읽히기 쉽다.
 * @param {number} delayMs 이동 전 대기(안내 문구를 읽을 시간).
 * @returns {void}
 */
function goToDashboard(delayMs) {
  const root = document.getElementById("foms-wizard-root");
  const href = ((root && root.getAttribute("data-exit-href")) || "").trim() || DASHBOARD_HREF;
  window.setTimeout(function () {
    // 끝난 마법사는 방문 기록에서 뺀다(뒤로 가기로 빈 마법사가 다시 열리지 않게).
    window.location.replace(href);
  }, delayMs);
}

/**
 * 등록은 됐지만 PUSH 를 다시 보내야 하므로 주문 화면으로 옮긴다.
 * @param {number|string} orderId 새 주문 번호.
 * @param {number} delayMs 이동 전 대기(안내 문구를 읽을 시간).
 * @returns {void}
 */
function goToOrder(orderId, delayMs) {
  window.setTimeout(function () {
    window.location.replace(ORDER_EDIT_HREF_PREFIX + encodeURIComponent(String(orderId)));
  }, delayMs);
}

/**
 * 시트 확인 → 주문 등록 → (등록 성공 시에만) 주문 기준 실측 PUSH.
 *
 * 등록이 실패하면 PUSH 를 보내지 않는다 — PUSH 가 나갔다면 주문은 반드시 있다.
 * PUSH 만 실패하면 주문은 그대로 두고 주문 화면에서 다시 보내도록 안내한다.
 * 본문은 서버가 등록된 주문으로 조립한다(``push-manual`` 에 text 를 보내지 않는다).
 * @returns {Promise<void>}
 */
function registerAndPush() {
  const client = window.fomsWizardDraftClient;
  if (!client || typeof client.submitOrder !== "function" || !state.sendable) {
    return Promise.resolve();
  }
  let changeNote = "";
  const noteInput = document.getElementById("foms-wizard-send-sheet-note");
  const noteWrap = document.getElementById("foms-wizard-send-sheet-note-wrap");
  if (noteWrap && !noteWrap.hidden && noteInput) {
    changeNote = noteInput.value.trim();
    if (!changeNote) {
      setStatus("이미 보낸 PUSH 가 있습니다 — 변경 사유를 적어 주세요", true);
      return Promise.resolve();
    }
  }
  lockButtons(true);
  lockSubmitButton(true);
  setStatus("주문 등록 중…");
  let orderId = null;
  return client
    .submitOrder()
    .then(function (result) {
      const data = result && result.data;
      if (!data || data.success !== true || !data.data || !data.data.order_id) {
        setStatus("주문 등록 실패 · " + submitErrorLabel(data) + " — PUSH 는 보내지 않았습니다", true);
        toggleSheet(false);
        lockButtons(false);
        lockSubmitButton(false);
        return null;
      }
      orderId = data.data.order_id;
      setStatus("주문 등록 완료 · 실측 PUSH 보내는 중…");
      const payload = { order_id: orderId, push_kind: "measure_room" };
      if (changeNote) {
        payload.change_note = changeNote;
      }
      return fetch(ENDPOINTS.channel.send, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(readBody);
    })
    .then(function (result) {
      if (!result) {
        return;
      }
      const body = result.body;
      toggleSheet(false);
      if (body && body.success === true) {
        setStatus("등록하고 실측 PUSH 완료 — 대시보드로 이동합니다");
        goToDashboard(REDIRECT_DELAY_MS);
        return;
      }
      const reason = (body && (body.message || body.error)) || reasonLabel(errorCode(result.status, body));
      window.alert(
        "주문은 등록됐습니다. 실측 PUSH 는 보내지 못했습니다.\n사유: " + reason +
        "\n주문 화면에서 [PUSH] → [실측 PUSH] 를 다시 눌러 주세요."
      );
      goToOrder(orderId, 0);
    })
    .catch(function () {
      if (orderId) {
        window.alert(
          "주문은 등록됐습니다. 실측 PUSH 결과를 확인하지 못했습니다(통신 끊김).\n" +
          "주문 화면의 발송 기록을 확인하고, 없으면 PUSH 를 다시 눌러 주세요."
        );
        goToOrder(orderId, 0);
        return;
      }
      setStatus("주문 등록 실패 · " + reasonLabel("network") + " — PUSH 는 보내지 않았습니다", true);
      lockButtons(false);
      lockSubmitButton(false);
    });
}

/**
 * 클릭 위임 바인딩(싱글톤).
 * @returns {void}
 */
function bind() {
  if (window.__FOMS_WIZARD_SEND_BOUND) {
    return;
  }
  window.__FOMS_WIZARD_SEND_BOUND = true;

  document.addEventListener("click", function (ev) {
    const target = ev.target;
    if (!target || typeof target.closest !== "function") {
      return;
    }
    const trigger = target.closest("[data-wizard-send]");
    if (trigger) {
      ev.preventDefault();
      if (state.busy) {
        return;
      }
      void openPreview(trigger.getAttribute("data-wizard-send"));
      return;
    }
    if (target.closest("[data-wizard-send-close]")) {
      ev.preventDefault();
      if (state.busy) {
        return;
      }
      toggleSheet(false);
      return;
    }
    if (target.closest("[data-wizard-register-only]")) {
      ev.preventDefault();
      if (state.busy || typeof window.FomsWizardSubmitOnly !== "function") {
        return;
      }
      toggleSheet(false);
      window.FomsWizardSubmitOnly();
      return;
    }
    if (target.closest("#foms-wizard-send-confirm")) {
      ev.preventDefault();
      if (state.busy) {
        return;
      }
      void confirmSend();
    }
  });
}

// 4단계 큰 버튼("등록하고 실측 PUSH")이 부른다 — 시트 확인 → 등록 → PUSH.
function FomsWizardRegisterWithPush() {
  if (state.busy) {
    return;
  }
  void openPreview("channel");
}

// wizard.js 의 닫기 확인창이 읽는다(발송 완료 + 등록 전이면 그냥 못 나간다).
function FomsWizardHasPendingSend() {
  return !!state.sentPendingSubmit;
}

export function startWizardSend(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }

  offer('FomsWizardSendReasonLabel', reasonLabel, { forOldScripts: true });
  offer('FomsWizardRegisterWithPush', FomsWizardRegisterWithPush, { forOldScripts: true });
  offer('FomsWizardHasPendingSend', FomsWizardHasPendingSend, { forOldScripts: true });
}
