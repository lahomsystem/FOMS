/** 직원 보내기 창의 여러 파일이 함께 쓰는 것. 방금 만든 링크 · 안내 글 · 서버에 보내기. */
import { NOTHING, html, setHtml } from '../shell/html';
import { ask } from '../shell/hub';

export interface Reply<T> {
  success?: boolean;
  data?: T | null;
  error?: string | null;
}

export interface Created {
  share_id: number;
  url: string;
  kind: string;
  token: string;
  to_phone?: string | null;
  sms_text?: string | null;
}

/** 링크 열쇠의 원문은 만든 직후의 답에만 있다. 기기에 남기지 않고 창이 열려 있는 동안만 들고 있는다. */
interface Issued {
  shareId: number;
  url: string;
  kind: string;
  token: string;
}

export const sending: { busy: boolean; issued: Issued | null } = { busy: false, issued: null };

export const KIND_LABELS: Readonly<Record<string, string>> = { drawing: '도면', estimate: '견적서', bundle: '도면·계약서' };

const ERROR_LABELS: Readonly<Record<string, string>> = {
  order_not_found: '주문을 찾을 수 없습니다',
  partner_order: '협력사 주문 — 고객 연락은 협력사가 합니다',
  unknown_kind: '알 수 없는 공유 종류입니다',
  share_not_found: '공유 링크를 찾을 수 없습니다',
  token_mismatch: '링크 정보가 맞지 않습니다 — 회수 후 다시 발급해 주세요',
  share_expired: '만료된 링크입니다 — 다시 발급해 주세요',
  share_revoked: '회수된 링크입니다 — 다시 발급해 주세요',
  no_valid_phone: '고객 휴대폰 번호가 올바르지 않습니다',
  not_configured: '문자 발신 설정이 없습니다 — 관리자에게 문의하세요',
  duplicate_send: '방금 발송을 시도했습니다 — 잠시 후 다시 시도해 주세요',
  invalid_phone: '수신 번호가 올바르지 않습니다',
  auth: '문자 인증 정보가 올바르지 않습니다',
  balance: '문자 잔액이 부족합니다',
  network: '네트워크 오류가 발생했습니다',
};

export function errorLabel(code: string | null | undefined): string {
  return ERROR_LABELS[code ?? ''] ?? (code || '알 수 없는 오류');
}

export function modalElement(): HTMLElement | null {
  return document.getElementById('erpShareModal');
}

export function setNotice(text: string): void {
  const notice = document.getElementById('erp-share-notice');
  if (!notice) return;
  notice.textContent = text;
  notice.classList.toggle('d-none', !text);
}

/** 지금 열어 둔 주문의 번호. 아직 저장하지 않은 새 주문이면 0 이다. */
export function currentOrderId(): number {
  return parseInt(String(ask<number | string>('ORDER_ID') ?? '0'), 10) || 0;
}

export function buttonOf(id: string): HTMLButtonElement | null {
  return document.getElementById(id) as HTMLButtonElement | null;
}

/** 단추 글을 1.5초 동안 바꿔 끝났음을 알린다. */
export function flash(button: HTMLElement | null, done: string): void {
  if (!button) return;
  const original = [...button.childNodes];
  setHtml(button, html`<i class="fas fa-check"></i> ${done}`);
  window.setTimeout(() => {
    setHtml(button, NOTHING);
    button.append(...original);
  }, 1500);
}

/** 카카오톡 단추는 카카오 열쇠가 있고 링크를 만든 뒤에만 눌린다. */
export function syncKakaoButton(): void {
  const button = buttonOf('erp-share-kakao-btn');
  if (!button) return;
  if (!modalElement()?.getAttribute('data-kakao-js-key')) {
    button.disabled = true;
    button.title = '카카오 공유 미설정 — 관리자에게 문의하세요';
    return;
  }
  button.disabled = !sending.issued?.url;
  button.title = button.disabled ? '먼저 링크를 발급하세요' : '';
}

/** 만든 주소를 보인다. 빈 글이면 그 칸을 감춘다. */
export function showIssued(url: string): void {
  const input = document.getElementById('erp-share-url') as HTMLInputElement | null;
  if (input) input.value = url;
  document.getElementById('erp-share-issued')?.classList.toggle('d-none', !url);
  syncKakaoButton();
}

export async function readReply<T>(address: string): Promise<Reply<T> | null> {
  const response = await fetch(address, { credentials: 'same-origin' });
  return await response.json() as Reply<T> | null;
}

export async function postJson<T>(address: string, payload: object): Promise<Reply<T> | null> {
  const response = await fetch(address, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return await response.json() as Reply<T> | null;
}
