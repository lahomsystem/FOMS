/** 손님에게 보낸 기록과 못 보낸 까닭 글. */

export interface Endpoint {
  preview: string;
  send: string;
  title: string;
}

/** 마지막으로 보낸 기록. */
export interface LastSend {
  sent_at?: string;
  error?: string;
}

export const ENDPOINTS: Record<'alimtalk' | 'channel', Endpoint> & Partial<Record<string, Endpoint>> = {
  alimtalk: {
    preview: "/api/erp/order-draft/alimtalk/preview",
    send: "/api/erp/order-draft/alimtalk/send",
    title: "알림톡 · 예약 내역",
  },
  channel: {
    preview: "/api/erp/order-draft/channel-push/preview",
    // 실측 PUSH 는 주문을 먼저 등록하고, 등록된 주문을 기준으로 보낸다.
    // 초안으로 보내기만 하고 등록을 놓치면 채널톡에는 왔는데 주문이 없게 된다.
    send: "/api/channel/push-manual",
    title: "등록하고 실측 PUSH",
  },
};

// 서버가 준 까닭 코드를 화면 글로 바꾼다. PC 화면의 알림톡 창(static/js/orders/erp-alimtalk-send.js)과
// 같은 글을 쓰고, 초안에만 있는 코드는 뒤에 덧붙였다.
const REASON_LABELS: Partial<Record<string, string>> = {
  order_not_found: "주문을 찾을 수 없습니다",
  not_configured: "알림톡 서버 설정이 없습니다",
  not_eligible: "실측 일정이 확정되지 않았습니다",
  no_valid_phone: "고객 연락처가 올바르지 않습니다",
  brand_profile_missing: "이 발주사의 알림톡 발신프로필이 아직 등록되지 않았습니다",
  auth: "알림톡 인증 정보가 올바르지 않습니다",
  balance: "알림톡 잔액이 부족합니다",
  template_mismatch: "승인된 템플릿과 본문이 일치하지 않습니다",
  invalid_phone: "수신 번호가 올바르지 않습니다",
  length_exceeded: "본문이 1,000자를 넘었습니다",
  network: "전송 중 네트워크 오류가 발생했습니다",
  draft_not_found: "초안을 찾을 수 없습니다. 새로고침 후 다시 시도해주세요",
  draft_flush_failed: "임시 저장에 실패했습니다. 잠시 후 다시 시도해주세요",
  not_found: "발송 기능이 아직 배포되지 않았습니다",
  server_error: "서버 오류가 발생했습니다",
  forbidden: "발송 권한이 없습니다",
  push_in_progress: "이미 전송 처리 중입니다. 잠시 후 다시 시도해주세요",
};

const TRACE_PREFIX: Partial<Record<string, string>> = { alimtalk: "알림톡", channel: "실측 PUSH" };

/**
 * 사유 코드를 사용자 문구로 바꾼다.
 * @param {string} code 서버 사유 코드.
 * @returns {string} 사용자에게 보여줄 한 줄.
 */
export function reasonLabel(code: string | null | undefined): string {
  return REASON_LABELS[code as string] || String(code || "알 수 없는 오류");
}

/**
 * ISO 타임스탬프를 한국 시각 `YYYY-MM-DD HH:mm` 모양으로 바꾼다.
 * 서버(JSONB)는 시간대 없는 UTC 를 저장하므로 오프셋이 없으면 UTC(`Z`)로 읽는다.
 * @param {string} value ISO 문자열.
 * @returns {string} 표시용 문자열.
 */
function formatStamp(value: string | null | undefined): string {
  const raw = String(value || "").trim();
  if (!raw) {
    return "";
  }
  let iso = raw.replace(" ", "T");
  if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(iso)) {
    iso += "Z";
  }
  const date = new Date(iso);
  if (isNaN(date.getTime())) {
    return raw.replace("T", " ").slice(0, 16);
  }
  const parts: Partial<Record<string, string>> = {};
  new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23"
  }).formatToParts(date).forEach(function (part) {
    parts[part.type] = part.value;
  });
  return parts.year + "-" + parts.month + "-" + parts.day + " " + parts.hour + ":" + parts.minute;
}

/**
 * 마지막 발송 흔적 한 줄을 그린다.
 * @param {string} kind "alimtalk" | "channel".
 * @param {Object|null} last 발송 이력({sent_at, error}).
 * @returns {void}
 */
export function renderTrace(kind: string, last: LastSend | null | undefined): void {
  const el = document.querySelector<HTMLElement>('[data-wizard-send-trace="' + kind + '"]');
  if (!el) {
    return;
  }
  let text = "";
  if (last && last.error) {
    text = TRACE_PREFIX[kind] + " · 마지막 시도 실패 · " + reasonLabel(last.error);
  } else if (last && last.sent_at) {
    text = TRACE_PREFIX[kind] + " · " + formatStamp(last.sent_at) + " 발송됨";
  }
  el.textContent = text;
  el.hidden = !text;
}
