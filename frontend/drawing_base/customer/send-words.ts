/** 고객에게 보내기 창에 나오는 글과 번호 모양. */

export type Kind = 'drawing' | 'estimate' | 'bundle';
export type Channel = 'kakao' | 'company' | 'mine';

/** 서버가 준 까닭 코드에 붙이는 글. 공유 창(erp-share.js)과 같은 글이다. */
const ERROR_LABELS: Record<string, string> = {
  order_not_found: '주문을 찾을 수 없습니다',
  share_not_found: '공유 링크를 찾을 수 없습니다',
  partner_order: '협력사 주문 — 고객 연락은 협력사가 합니다',
  unknown_kind: '알 수 없는 공유 종류입니다',
  snapshot_too_large: '보낼 내용이 너무 큽니다',
  token_mismatch: '링크 정보가 맞지 않습니다 — 회수 후 다시 발급해 주세요',
  share_expired: '만료된 링크입니다 — 다시 발급해 주세요',
  share_revoked: '회수된 링크입니다 — 다시 발급해 주세요',
  no_valid_phone: '고객 휴대폰 번호가 올바르지 않습니다',
  not_configured: '문자 발신 설정이 없습니다 — 관리자에게 문의하세요',
  duplicate_send: '방금 발송을 시도했습니다 — 잠시 후 다시 시도해 주세요',
  invalid_phone: '수신 번호가 올바르지 않습니다',
  INVALID_PHONE: '수신 번호가 올바르지 않습니다',
  template_mismatch: '승인된 템플릿과 본문이 일치하지 않습니다',
  length_exceeded: '본문이 1,000자를 넘었습니다',
  auth: '문자 인증 정보가 올바르지 않습니다',
  balance: '문자 잔액이 부족합니다',
  network: '네트워크 오류가 발생했습니다',
  unknown: '보냈는지 확인되지 않는 오류가 났습니다',
};
export const CHANNEL_LABELS: Record<Channel, string> = { kakao: '알림톡', company: '회사 문자', mine: '내 문자 앱' };
export const SUBMIT_LABELS: Record<Channel, string> = { kakao: '알림톡 보내기', company: '회사 문자 보내기', mine: '내 문자 앱 열기' };
export const UNSURE = '보냈는지 확실하지 않아요 — 잠시 뒤 새로고침해 상태 줄을 확인하세요';

export function label(code: unknown): string {
  const key = String(code || '알 수 없는 오류');
  return ERROR_LABELS[key] || key;
}

/** 숫자만 남긴다. 휴대폰 번호 모양이 아니면 빈 글이다. 마지막 판정은 서버가 한다. */
export function normalizePhone(raw: string): string {
  const digits = raw.replace(/[^0-9]/g, '');
  return /^01[016789][0-9]{7,8}$/.test(digits) ? digits : '';
}

export function hyphenPhone(digits: string): string {
  const middle = digits.length - 4;
  return `${digits.slice(0, 3)}-${digits.slice(3, middle)}-${digits.slice(middle)}`;
}

/** 문자 앱을 여는 주소. 애플 기기는 본문을 잇는 글자가 다르다. */
export function smsHref(phone: string, text: string): string {
  const separator = /iPad|iPhone|iPod|Macintosh/.test(navigator.userAgent) ? '&' : '?';
  return `sms:${phone}${separator}body=${encodeURIComponent(text)}`;
}
