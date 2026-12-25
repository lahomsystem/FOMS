/** 채널톡과 알림톡을 보낸다. */
import { ask, offer } from '../shell/hub';
import { buildConversionText, sliceConversionTextForChannelPush } from './conversion-text';
import type { Fields } from './model';
import { saveNow, showConflictBanner, syncVersion } from './save';
import { hasLeft, isEditable, isOpen, setStatus, state } from './state';

/** 서버의 답. 빈 답이 올 수도 있다. */
export type Answer<T extends object = Fields> = { success?: boolean; error?: unknown; message?: unknown; data?: T | null } | null;

type PushKind = "measurement" | "drawing";

interface AlimtalkRecord extends Fields {
  sent_at?: string | null;
  error?: string | null;
}

interface AlimtalkPreview {
  configured?: boolean;
  eligible?: boolean;
  ineligible_reason?: string | null;
  text?: string | null;
  last?: AlimtalkRecord | null;
}

export interface SendOutcome {
  sent?: boolean;
  error?: string | null;
  last?: AlimtalkRecord | null;
}

/** 서버에 묻고 답을 `onAnswer` 에 넘긴다. 그사이 다른 주문을 열었으면 아무것도 하지 않는다. */
export function askServer<T extends object>(
  orderId: string, url: string, options: RequestInit, brokenText: string, onAnswer: (body: Answer<T>) => void,
): void {
  fetch(url, { credentials: "same-origin", ...options })
    .then((res) => res.json() as Promise<Answer<T>>)
    .then((body) => {
      if (isOpen(orderId)) onAnswer(body);
    })
    .catch(() => {
      if (isOpen(orderId)) setStatus(brokenText, "error");
    });
}

export function postJson(body: object): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

/** 보내지 못한 까닭. 서버가 알려 주지 않았으면 연결 문제로 본다. */
export function failureCode(body: Answer<SendOutcome>): unknown {
  return (body && (body.error || (body.data && body.data.error))) || "network";
}

/** 이미 보낸 주문이면 서버가 바뀐 내용을 적으라고 거절한다. 그때 한 번만 물어보고 다시 보낸다. */
function pushManual(orderId: string, text: string, pushKind: PushKind, changeNote: string, resendUsed: boolean): void {
  const body = { order_id: orderId, text: text, push_kind: pushKind, ...(changeNote && { change_note: changeNote }) };
  askServer(orderId, "/api/channel/push-manual", postJson(body), "채널톡 전송 실패(네트워크)", (answer) => {
    if (answer && answer.success) {
      setStatus(pushKind === "drawing" ? "발주 PUSH 전송 완료" : "영발 PUSH 전송 완료", "saved");
      syncVersion(orderId); // 서버가 보낸 기록을 남기며 주문의 번호를 올린다. 맞춰 두지 않으면 다음 저장이 부딪힌다.
      return;
    }
    const msg = String((answer && (answer.error || answer.message)) || "채널톡 전송 실패");
    if (resendUsed || !msg.includes("재전송 시 변경 내용")) setStatus(msg, "error");
    else resendWithNote(orderId, text, pushKind);
  });
}

function resendWithNote(orderId: string, text: string, pushKind: PushKind): void {
  const note = window.prompt("이미 전송된 이력이 있습니다. 변경 내용을 입력하면 재전송합니다.", "");
  if (!note || !note.trim()) {
    setStatus("채널톡 전송 취소", "");
    return;
  }
  setStatus("채널톡 재전송 중…", "saving");
  pushManual(orderId, text, pushKind, note.trim(), true);
}

export function requestPush(pushKind: PushKind): void {
  if (!state || !isEditable()) return;
  const text = sliceConversionTextForChannelPush(buildConversionText());
  if (!text) {
    setStatus("변환할 내용이 없습니다. 주문 정보를 입력해주세요.", "error");
    return;
  }
  // 밀린 자동 저장을 먼저 끝낸다. 보낸 뒤에 저장하면 그사이 올라간 번호와 부딪힌다.
  const orderId = state.orderId;
  ensureSavedForSend().then(function (ok) {
    if (!ok || !isOpen(orderId)) return;
    setStatus(pushKind === "drawing" ? "발주 PUSH 전송 중…" : "영발 PUSH 전송 중…", "saving");
    pushManual(orderId, text, pushKind, "", false);
  });
}

export function requestChannelPush(): void {
  requestPush("measurement");
}

/** PC 주문 화면의 erp-alimtalk-send.js 와 같은 글이어야 한다. */
const ALIMTALK_REASONS: Record<string, string> = {
  order_not_found: "주문을 찾을 수 없습니다",
  partner_order: "협력사 주문 — 고객 연락은 협력사가 합니다",
  not_configured: "알림톡 서버 설정이 없습니다",
  not_eligible: "실측 일정이 확정되지 않았습니다",
  no_valid_phone: "고객 휴대폰 번호가 올바르지 않습니다",
  brand_profile_missing: "이 발주사의 알림톡 발신프로필이 아직 등록되지 않았습니다",
  auth: "알림톡 인증 정보가 올바르지 않습니다",
  balance: "알림톡 잔액이 부족합니다",
  template_mismatch: "승인된 템플릿과 본문이 일치하지 않습니다",
  invalid_phone: "수신 번호가 올바르지 않습니다",
  length_exceeded: "본문이 1,000자를 넘었습니다",
  network: "전송 중 네트워크 오류가 발생했습니다",
};

function alimtalkReason(code: unknown): string {
  return ALIMTALK_REASONS[String(code)] || String(code || "알 수 없는 오류");
}

/** 보낸 기록을 보여 주는 옛 스크립트 둘이 까닭 글을 이 이름으로 찾는다. PC 주문 화면이 먼저 걸어 두었으면 그것을 쓴다. */
export function offerAlimtalkReason(): void {
  if (!ask("erpAlimtalkReasonLabel")) offer("erpAlimtalkReasonLabel", alimtalkReason, { forOldScripts: true });
}

/** 마지막으로 보낸 기록을 알린다. 화면에 그리는 일은 erp-alimtalk-trace.js 가 듣고 한다. */
export function publishAlimtalkTrace(record: unknown): void {
  document.dispatchEvent(
    new CustomEvent("foms:alimtalk-trace-update", { detail: { record: record || null } })
  );
}

function publishAgain(): void {
  document.removeEventListener("DOMContentLoaded", publishAgain);
  if (state && !hasLeft()) publishAlimtalkTrace(state.structured.alimtalk_measurement);
}

/** 주문이 먼저 오고 erp-alimtalk-trace.js 가 늦게 실리면 알림을 듣지 못한다. 스크립트가 모두 돈 뒤에 한 번 더 알린다. */
export function publishAgainWhenReady(): void {
  if (document.readyState !== "complete") document.addEventListener("DOMContentLoaded", publishAgain);
}

function sendAlimtalk(orderId: string): void {
  setStatus("알림톡 발송 중…", "saving");
  const brokenText = "알림톡 발송 실패 · " + alimtalkReason("network");
  askServer<SendOutcome>(orderId, "/api/kakao/alimtalk/send-manual/" + orderId, { method: "POST" }, brokenText, (body) => {
    const last = body && body.data ? body.data.last : null;
    if (last) {
      state.structured.alimtalk_measurement = last;
      publishAlimtalkTrace(last);
    }
    if (body && body.success && body.data && body.data.sent) setStatus("알림톡 발송 완료", "saved");
    else setStatus("알림톡 발송 실패 · " + alimtalkReason(failureCode(body)), "error");
  });
}

/**
 * 저장하지 않은 것이 있으면 먼저 저장하고, 보내도 되는지 알려 준다.
 * 알림톡과 공유 화면은 저장된 주문으로 만들어지므로, 그냥 보내면 화면에 보이는 것과 다른 내용이 손님에게 간다.
 */
export function ensureSavedForSend(): Promise<boolean> {
  if (!state || !state.dirty || !isEditable()) return Promise.resolve(true);
  if (state.saving) {
    setStatus("저장 중입니다. 잠시 후 다시 시도해주세요.", "error");
    return Promise.resolve(false);
  }
  return saveNow({ explicit: true }).then(function (ok: boolean) {
    if (!ok) {
      // 다른 사람이 먼저 고쳤다는 안내를 "저장 실패" 글이 덮지 않게 한다.
      if (state && state.conflict) showConflictBanner();
      else setStatus("저장 실패 — 저장 후 다시 시도해주세요.", "error");
    }
    return !!ok;
  });
}

export function requestAlimtalk(): void {
  if (!state) return;
  const orderId = state.orderId;
  ensureSavedForSend().then(function (ok) {
    // 저장하는 동안 다른 손님이나 다른 화면으로 갔으면 보내기를 이어 가지 않는다.
    if (ok && isOpen(orderId)) _requestAlimtalkSaved();
  });
}

/** 저장이 끝난 뒤 보낼 글을 받아 와 직원에게 보여 주고 묻는다. */
function _requestAlimtalkSaved(): void {
  if (!state) return;
  const orderId = state.orderId;
  setStatus("알림톡 미리보기 불러오는 중…", "saving");
  const brokenText = "미리보기 실패 · " + alimtalkReason("network");
  askServer<AlimtalkPreview>(orderId, "/api/kakao/alimtalk/preview/" + orderId, {}, brokenText, (body) => {
    if (!body || !body.success || !body.data) {
      setStatus("미리보기 실패 · " + alimtalkReason(body && body.error), "error");
      return;
    }
    confirmAlimtalk(orderId, body.data);
  });
}

function confirmAlimtalk(orderId: string, preview: AlimtalkPreview): void {
  const { configured, eligible, ineligible_reason: reason, last, text } = preview;
  if (!configured) {
    setStatus("알림톡 서버 설정이 없습니다", "error");
    return;
  }
  if (!eligible) {
    setStatus("발송 불가 · " + alimtalkReason(reason), "error");
    return;
  }
  const warn = last && (last.sent_at || last.error)
    ? "\n\n[주의] 이미 발송 이력이 있습니다. 확인 시 고객에게 다시 발송됩니다."
    : "";
  if (window.confirm("아래 내용으로 알림톡을 발송합니다.\n\n" + (text || "") + warn)) sendAlimtalk(orderId);
  else setStatus("", "");
}
