/** 손님이 로그인 없이 도면을 볼 공유 주소를 만들어 복사하고 문자로 보낸다. */
import { askServer, ensureSavedForSend, failureCode, postJson } from './send';
import type { SendOutcome } from './send';
import { isOpen, setStatus, state } from './state';

/** `token` 은 이 답에만 온다. 어디에도 적어 두지 않으므로 문자는 만든 직후에만 보낼 수 있다. */
interface ShareLink {
  url: string;
  share_id: string | number;
  token: string;
}

const SHARE_REASONS: Record<string, string> = {
  order_not_found: "주문을 찾을 수 없습니다",
  partner_order: "협력사 주문 — 고객 연락은 협력사가 합니다",
  token_mismatch: "링크 정보가 맞지 않습니다 — 다시 발급해 주세요",
  share_expired: "만료된 링크입니다 — 다시 발급해 주세요",
  share_revoked: "회수된 링크입니다 — 다시 발급해 주세요",
  no_valid_phone: "고객 휴대폰 번호가 올바르지 않습니다",
  not_configured: "문자 발신 설정이 없습니다",
  duplicate_send: "방금 발송을 시도했습니다 — 잠시 후 다시 시도해 주세요",
  network: "네트워크 오류가 발생했습니다",
};

function shareReason(code: unknown): string {
  return SHARE_REASONS[String(code)] || String(code || "알 수 없는 오류");
}

function copyShareUrl(url: string): void {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(url).then(
      function () {
        setStatus("공유 링크 복사됨 (30일 유효)", "saved");
      },
      function () {
        setStatus("복사 실패 — 문자 발송으로 전달해 주세요.", "error");
      }
    );
    return;
  }
  setStatus("복사 실패 — 문자 발송으로 전달해 주세요.", "error");
}

function sendShareSms(shareId: string | number, token: string, orderId: string): void {
  setStatus("공유 링크 문자 발송 중…", "saving");
  const brokenText = "문자 발송 실패 · " + shareReason("network");
  askServer<SendOutcome>(orderId, "/api/share/send-sms/" + shareId, postJson({ token: token }), brokenText, (body) => {
    if (body && body.success && body.data && body.data.sent) setStatus("공유 링크 문자 발송 완료", "saved");
    else setStatus("문자 발송 실패 · " + shareReason(failureCode(body)), "error");
  });
}

export function requestShare(): void {
  if (!state) return;
  if (!window.confirm("고객이 로그인 없이 볼 수 있는 도면 열람 링크를 발급할까요?\n(링크는 30일간 유효합니다)")) {
    return;
  }
  const orderId = state.orderId;
  ensureSavedForSend().then(function (ok) {
    // 저장하는 동안 다른 손님이나 다른 화면으로 갔으면 보내기를 이어 가지 않는다.
    if (ok && isOpen(orderId)) _requestShareSaved();
  });
}

/** 저장이 끝난 뒤 공유 주소를 만든다. */
function _requestShareSaved(): void {
  if (!state) return;
  const orderId = state.orderId;
  setStatus("공유 링크 발급 중…", "saving");
  const brokenText = "공유 링크 발급 실패 · " + shareReason("network");
  askServer<ShareLink>(orderId, "/api/share/create/" + orderId, postJson({ kind: "drawing" }), brokenText, (body) => {
    if (!body || !body.success || !body.data) {
      setStatus("공유 링크 발급 실패 · " + shareReason(body && body.error), "error");
      return;
    }
    const { url, share_id: shareId, token } = body.data;
    copyShareUrl(url);
    if (window.confirm("고객 휴대폰으로 링크를 문자로도 보낼까요?")) sendShareSms(shareId, token, orderId);
  });
}
