/** 보내기 창에 본문과 지난 기록을 채우고, 되는 일과 안 되는 까닭을 알린다. */
import '../shell/shared-scripts';

declare global {
  interface Window {
    fomsErpAutosave?: { isDirty?: () => boolean };
    erpToastVisibleHere?: () => boolean;
  }
}

/** 이 주문에 마지막으로 보낸 기록. */
export interface LastSend {
  sent_at?: string | null;
  error?: string | null;
}

/** 서버가 저장된 주문으로 만들어 준 본문과, 지금 보내도 되는지. */
export interface Preview {
  text?: string;
  configured?: boolean;
  eligible?: boolean;
  ineligible_reason?: string | null;
  last?: LastSend | null;
}

export type Level = 'error' | 'done';

// 태블릿 실측 화면(tablet-measure-form.js)에도 같은 글이 있다. 한쪽을 고치면 다른 쪽도 고친다.
const REASON_LABELS: Record<string, string> = {
  order_not_found: '주문을 찾을 수 없습니다',
  partner_order: '협력사 주문 — 고객 연락은 협력사가 합니다',
  not_configured: '알림톡 서버 설정이 없습니다',
  not_eligible: '실측 일정이 확정되지 않았습니다',
  no_valid_phone: '고객 휴대폰 번호가 올바르지 않습니다',
  brand_profile_missing: '이 발주사의 알림톡 발신프로필이 아직 등록되지 않았습니다',
  auth: '알림톡 인증 정보가 올바르지 않습니다',
  balance: '알림톡 잔액이 부족합니다',
  template_mismatch: '승인된 템플릿과 본문이 일치하지 않습니다',
  invalid_phone: '수신 번호가 올바르지 않습니다',
  length_exceeded: '본문이 1,000자를 넘었습니다',
  network: '전송 중 네트워크 오류가 발생했습니다',
};

export function reasonLabel(code: string | null | undefined): string {
  return REASON_LABELS[code as string] || String(code || '알 수 없는 오류');
}

/** 저장하지 않은 내용이 남아 있는지 본다. */
export function isDirty(): boolean {
  const autosave = window.fomsErpAutosave;
  return !!(autosave && typeof autosave.isDirty === 'function' && autosave.isDirty());
}

/** 요소가 지금 화면에 그려져 있는지 본다. 감춘 영역에 있으면 아니다. */
function isShown(el: Element | null): boolean {
  return !!(el && el.getClientRects && el.getClientRects().length);
}

/** 상태 줄이 없는 휴대폰에서 알린다. 토스트 자리가 있어도 감춘 영역이면 안 보이므로, 그때는 확인 창을 띄운다. */
function notifyVisible(text: string): void {
  const toastVisible = typeof window.erpToastVisibleHere === 'function'
    ? window.erpToastVisibleHere()
    : false;
  if (toastVisible) {
    window.fomsShowToast!(text);
    return;
  }
  window.alert(text);
}

/**
 * 단추 옆 상태 줄을 바꾼다.
 * 상태 줄은 PC 화면에만 있다. 휴대폰에서도 결과를 알아야 하므로, 상태 줄이 안 보이면 실패는 확인 창으로
 * (보내기 창의 안내 줄이 이미 보이면 그것으로 넉넉하다), 보냈다는 말은 토스트로 알린다. 보내는 중이라는 말은 띄우지 않는다.
 */
export function setStatus(text: string, level?: Level): void {
  const nodes = document.querySelectorAll('.erp-alimtalk-status');
  let shown = false;
  for (let i = 0; i < nodes.length; i += 1) {
    nodes[i]!.textContent = text || '';
    if (isShown(nodes[i]!)) shown = true;
  }
  if (shown || !text) return;
  if (level === 'error') {
    if (isShown(document.getElementById('erp-alimtalk-notice'))) return;
    window.alert(text);
  } else if (level === 'done') {
    notifyVisible(text);
  }
}

/** 보내기 창 맨 위 안내 줄. 빈 글이면 감춘다. */
export function setNotice(text: string): void {
  const el = document.getElementById('erp-alimtalk-notice');
  if (!el) return;
  el.textContent = text || '';
  el.classList.toggle('d-none', !text);
}

const KST_MINUTE = (function () {
  try {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    });
  } catch (e) { return null; }
})();

/** 서버 시각을 한국 시각 `YYYY-MM-DD HH:MM` 으로 바꾼다. 시간대가 안 적힌 값은 세계 표준시이고, 못 읽으면 앞 16자를 그대로 쓴다. */
function toKstMinute(value: string): string {
  const raw = String(value || '');
  if (!raw) return '';
  let iso = raw.replace(' ', 'T');
  if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(iso)) iso += 'Z';
  const d = new Date(iso);
  if (!KST_MINUTE || isNaN(d.getTime())) return raw.replace('T', ' ').slice(0, 16);
  const p: Record<string, string> = {};
  KST_MINUTE.formatToParts(d).forEach(function (part) { p[part.type] = part.value; });
  return p.year + '-' + p.month + '-' + p.day + ' ' + p.hour + ':' + p.minute;
}

/** 마지막으로 보낸 기록 줄. 기록이 없으면 감춘다. */
function setLast(last: LastSend | null | undefined): void {
  const el = document.getElementById('erp-alimtalk-last');
  if (!el) return;
  let text = '';
  if (last && last.error) {
    text = '마지막 시도 실패 · ' + reasonLabel(last.error);
  } else if (last && last.sent_at) {
    text = '최근 발송 · ' + toKstMinute(last.sent_at);
  }
  el.textContent = text;
  el.classList.toggle('d-none', !text);
}

/** 보내기 창. 창이 없거나 bootstrap 이 안 실렸으면 null 이다. */
export function sendModal() {
  const el = document.getElementById('erpAlimtalkModal');
  if (!el || !window.bootstrap || !window.bootstrap.Modal) return null;
  return window.bootstrap.Modal.getOrCreateInstance!(el);
}

/** 지금 보낼 수 없는 까닭. 보낼 수 있으면 빈 글이다. */
function blockedReason(data: Preview): string {
  if (!data.configured) return '서버 미설정 — 관리자에게 알림톡 발신 설정을 요청해주세요.';
  if (!data.eligible) return '발송 불가 — ' + reasonLabel(data.ineligible_reason);
  if (isDirty()) return '저장되지 않은 변경이 있습니다. 저장 후 발송해주세요.';
  return '';
}

/** 받아 온 본문으로 창을 채운다. 보낼 수 있는지를 돌려준다. */
export function fillModal(data: Preview): boolean {
  const pre = document.getElementById('erp-alimtalk-preview');
  const confirmBtn = document.getElementById('erp-alimtalk-confirm-btn') as HTMLButtonElement | null;
  if (pre) pre.textContent = data.text || '';
  setLast(data.last);

  const blocked = blockedReason(data);
  const sendable = !blocked;
  if (sendable && data.last && (data.last.sent_at || data.last.error)) {
    setNotice('이미 발송 이력이 있습니다. 확인 시 고객에게 다시 발송됩니다.');
  } else {
    setNotice(blocked);
  }
  if (confirmBtn) {
    confirmBtn.disabled = !sendable;
    confirmBtn.title = blocked;
  }
  return sendable;
}
