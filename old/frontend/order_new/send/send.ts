/** 주문을 등록하고 손님에게 안내를 보낸다. */
import { ask, offer } from '../../shell/hub';
import { draftKey, errorCode, readBody, state, type Answer, type DraftClient, type SubmitReply } from './server';
import { lockButtons, lockSubmitButton, markPendingSubmit, openPreview, setStatus, toggleSheet } from './sheet';
import { ENDPOINTS, reasonLabel, renderTrace } from './trace';

declare global {
  interface Window {
    __FOMS_WIZARD_SEND_BOUND?: boolean;
  }
}

// PUSH 가 실패했을 때 가는 주문 화면 주소. 재전송은 그 화면의 PUSH 가 맡는다.
const ORDER_EDIT_HREF_PREFIX = "/edit/";
// 등록하고 PUSH 가 다 성공하면 가는 곳(루트 data-exit-href 가 없을 때의 기본값).
const DASHBOARD_HREF = "/erp/dashboard";
const REDIRECT_DELAY_MS = 1200;

/** 확인한 글을 보내는 요청의 공통 모양. */
function postJson(url: string, payload: object): Promise<Answer> {
  return fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then(readBody);
}

/** 발송 답을 화면에 보여 준다. */
function showSendResult(kind: string, title: string, result: Answer): void {
  const body = result.body;
  const data = (body && body.data) || null;
  if (data && data.last) {
    renderTrace(kind, data.last);
  }
  if (body && body.success === true && data && data.sent) {
    if (!data.last) {
      renderTrace(kind, { sent_at: new Date().toISOString() });
    }
    setStatus(title + " 발송 완료 — 아직 주문 등록 전입니다. 아래 등록 버튼을 눌러 주세요");
    markPendingSubmit();
    toggleSheet(false);
    return;
  }
  const label = reasonLabel(errorCode(result.status, body));
  setStatus(title + " 발송 실패 · " + label, true);
  const notice = document.getElementById("foms-wizard-send-sheet-notice");
  if (notice) {
    notice.textContent = "발송 실패 — " + label;
    notice.hidden = false;
  }
}

/** 시트 확인 → 실제 발송 POST. */
function confirmSend(): Promise<void> {
  if (state.kind === "channel") {
    return registerAndPush();
  }
  const kind = state.kind;
  const conf = kind ? ENDPOINTS[kind] : null;
  const key = draftKey();
  if (!kind || !conf || !key || !state.sendable) {
    return Promise.resolve();
  }
  lockButtons(true);
  setStatus(conf.title + " 발송 중…");
  return postJson(conf.send, { draft_key: key })
    .then(function (result) {
      showSendResult(kind, conf.title, result);
    })
    .catch(function () {
      const label = reasonLabel("network");
      setStatus(conf.title + " 발송 실패 · " + label, true);
    })
    .then(function () {
      lockButtons(false);
    });
}

/** 등록 실패 응답을 한 줄 문구로 바꾼다(빠진 칸 이름까지). */
function submitErrorLabel(data: SubmitReply | null | undefined): string {
  if (data && data.error === "VALIDATION" && Array.isArray(data.fields) && data.fields.length) {
    return "빠진 칸이 있습니다: " + data.fields.join(", ");
  }
  return (data && data.error) || "주문 등록에 실패했습니다";
}

/**
 * 등록하고 PUSH 까지 끝났으므로 대시보드로 옮긴다(마법사 [주문 등록] 과 같은 곳).
 * 주문 수정 화면은 입력 화면처럼 보여 "아직 등록이 안 됐다" 로 읽히기 쉽다.
 */
function goToDashboard(delayMs: number): void {
  const root = document.getElementById("foms-wizard-root");
  const href = ((root && root.getAttribute("data-exit-href")) || "").trim() || DASHBOARD_HREF;
  window.setTimeout(function () {
    // 끝난 마법사는 방문 기록에서 뺀다(뒤로 가기로 빈 마법사가 다시 열리지 않게).
    window.location.replace(href);
  }, delayMs);
}

/** 등록은 됐지만 PUSH 를 다시 보내야 하므로 주문 화면으로 옮긴다. */
function goToOrder(orderId: number | string, delayMs: number): void {
  window.setTimeout(function () {
    window.location.replace(ORDER_EDIT_HREF_PREFIX + encodeURIComponent(String(orderId)));
  }, delayMs);
}

/** 다시 보내는 PUSH 면 변경 사유를 읽는다. 사유 칸이 숨어 있으면 빈 문자열이다. */
function readChangeNote(): string | null {
  const noteInput = document.querySelector<HTMLInputElement>("#foms-wizard-send-sheet-note");
  const noteWrap = document.getElementById("foms-wizard-send-sheet-note-wrap");
  if (!noteWrap || noteWrap.hidden || !noteInput) {
    return "";
  }
  const changeNote = noteInput.value.trim();
  if (!changeNote) {
    setStatus("이미 보낸 PUSH 가 있습니다 — 변경 사유를 적어 주세요", true);
    return null;
  }
  return changeNote;
}

/** 확인 창을 닫거나 실패한 뒤에 잠근 단추를 다시 푼다. */
function unlockAll(): void {
  lockButtons(false);
  lockSubmitButton(false);
}

/** 등록된 주문 번호를 꺼낸다. 등록에 실패했으면 알리고 null 을 준다. */
function registeredId(data: SubmitReply | null | undefined): number | string | null {
  if (!data || data.success !== true || !data.data || !data.data.order_id) {
    setStatus("주문 등록 실패 · " + submitErrorLabel(data) + " — PUSH 는 보내지 않았습니다", true);
    toggleSheet(false);
    unlockAll();
    return null;
  }
  return data.data.order_id;
}

/** 등록한 주문의 실측 PUSH 를 보낸다. */
function pushMeasure(orderId: number | string, changeNote: string): Promise<Answer> {
  setStatus("주문 등록 완료 · 실측 PUSH 보내는 중…");
  const payload: { order_id: number | string; push_kind: string; change_note?: string } = {
    order_id: orderId,
    push_kind: "measure_room",
  };
  if (changeNote) {
    payload.change_note = changeNote;
  }
  return postJson(ENDPOINTS.channel.send, payload);
}

/** PUSH 답에 따라 대시보드나 주문 화면으로 옮긴다. */
function finishPush(orderId: number | string, result: Answer): void {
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
}

/** 통신이 끊겼을 때. 주문이 생겼으면 주문 화면으로, 아니면 다시 누를 수 있게 푼다. */
function failRegister(orderId: number | string | null): void {
  if (orderId) {
    window.alert(
      "주문은 등록됐습니다. 실측 PUSH 결과를 확인하지 못했습니다(통신 끊김).\n" +
      "주문 화면의 발송 기록을 확인하고, 없으면 PUSH 를 다시 눌러 주세요."
    );
    goToOrder(orderId, 0);
    return;
  }
  setStatus("주문 등록 실패 · " + reasonLabel("network") + " — PUSH 는 보내지 않았습니다", true);
  unlockAll();
}

/**
 * 시트 확인 → 주문 등록 → (등록 성공 시에만) 주문 기준 실측 PUSH.
 *
 * 등록이 실패하면 PUSH 를 보내지 않는다 — PUSH 가 나갔다면 주문은 반드시 있다.
 * PUSH 만 실패하면 주문은 그대로 두고 주문 화면에서 다시 보내도록 안내한다.
 * 본문은 서버가 등록된 주문으로 조립한다(``push-manual`` 에 text 를 보내지 않는다).
 */
function registerAndPush(): Promise<void> {
  const client = ask<DraftClient>('fomsWizardDraftClient');
  if (!client || typeof client.submitOrder !== "function" || !state.sendable) {
    return Promise.resolve();
  }
  const changeNote = readChangeNote();
  if (changeNote === null) {
    return Promise.resolve();
  }
  lockButtons(true);
  lockSubmitButton(true);
  setStatus("주문 등록 중…");
  let orderId: number | string | null = null;
  return client
    .submitOrder()
    .then(function (result) {
      orderId = registeredId(result && result.data);
      return orderId === null ? null : pushMeasure(orderId, changeNote);
    })
    .then(function (result) {
      if (result) {
        finishPush(orderId!, result); // 답이 있으면 주문 번호를 받은 뒤다.
      }
    })
    .catch(function () {
      failRegister(orderId);
    });
}

/** 비상 등록. 마법사가 내놓은 것이 있을 때만 창을 닫고 부른다. */
function submitOnly(): void {
  const submit = ask<() => void>('FomsWizardSubmitOnly');
  if (typeof submit !== "function") {
    return;
  }
  toggleSheet(false);
  submit();
}

/** 누른 자리가 하는 일을 고른다. */
function actionFor(target: Element): (() => void) | null {
  const trigger = target.closest("[data-wizard-send]");
  if (trigger) {
    return () => void openPreview(trigger.getAttribute("data-wizard-send"));
  }
  if (target.closest("[data-wizard-send-close]")) {
    return () => toggleSheet(false);
  }
  if (target.closest("[data-wizard-register-only]")) {
    return submitOnly;
  }
  if (target.closest("#foms-wizard-send-confirm")) {
    return () => void confirmSend();
  }
  return null;
}

/** 보내는 중에는 아무 일도 하지 않는다. */
function onClick(ev: Event): void {
  const target = ev.target as Element | null;
  if (!target || typeof target.closest !== "function") {
    return;
  }
  const action = actionFor(target);
  if (!action) {
    return;
  }
  ev.preventDefault();
  if (!state.busy) {
    action();
  }
}

/** 클릭 위임 바인딩(싱글톤). */
function bind(): void {
  if (window.__FOMS_WIZARD_SEND_BOUND) {
    return;
  }
  window.__FOMS_WIZARD_SEND_BOUND = true; // noqa: FOMS1 — 옛 스크립트도 이 이름을 보고 한 번만 묶는다
  document.addEventListener("click", onClick); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
}

// 4단계 큰 버튼("등록하고 실측 PUSH")이 부른다 — 시트 확인 → 등록 → PUSH.
function FomsWizardRegisterWithPush(): void {
  if (state.busy) {
    return;
  }
  void openPreview("channel");
}

// wizard.js 의 닫기 확인창이 읽는다(발송 완료 + 등록 전이면 그냥 못 나간다).
function FomsWizardHasPendingSend(): boolean {
  return !!state.sentPendingSubmit;
}

export function startWizardSend(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  } else {
    bind();
  }

  offer('FomsWizardSendReasonLabel', reasonLabel, { forOldScripts: true });
  offer('FomsWizardRegisterWithPush', FomsWizardRegisterWithPush, { forOldScripts: true });
  offer('FomsWizardHasPendingSend', FomsWizardHasPendingSend, { forOldScripts: true });
}
