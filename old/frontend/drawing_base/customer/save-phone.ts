/** 고객에게 보내며 적은 번호를 주문의 고객 번호로도 저장한다. */
import { reasonText } from '../../shell/api';
import { type Refusal, attr } from './dom';
import { hyphenPhone, label, normalizePhone } from './send-words';

interface Saved {
  ok: boolean;
  error: string;
}

declare global {
  interface Window {
    FomsCustomerSend?: { savePhone: typeof savePhone };
  }
}

function refusedText(data: Refusal | null, status: number): string {
  if (data?.error === 'CONFLICT') return '주문이 다른 곳에서 먼저 바뀌었어요 — 주문 화면에서 고쳐 주세요';
  if (data?.error === 'INLINE_DISABLED') return '주문 번호 저장은 주문 화면에서 해 주세요';
  return reasonText(data?.message) || reasonText(data?.error) || `HTTP ${status}`;
}

/** 그새 주문이 바뀌었으면 서버가 거절하도록 창을 그린 때의 시각을 함께 보낸다. */
export async function savePhone(orderId: string, phone: string, root?: Element | null): Promise<Saved> {
  const digits = normalizePhone(String(phone || ''));
  const headers: Record<string, string> = { 'Content-Type': 'application/json', Accept: 'application/json' };
  const stamp = attr(root || document.getElementById('dwCustomerSendModal'), 'data-structured-updated-at');
  if (stamp) headers['X-If-Match'] = stamp;
  try {
    const response = await fetch(`/api/orders/${encodeURIComponent(orderId)}/structured/fields`, {
      method: 'PATCH',
      credentials: 'same-origin',
      headers,
      body: JSON.stringify({ field: 'parties.customer.phone', value: digits ? hyphenPhone(digits) : String(phone || '') }),
    });
    const data = await response.json() as Refusal | null;
    if (response.ok && data?.success) return { ok: true, error: '' };
    return { ok: false, error: refusedText(data, response.status) };
  } catch {
    return { ok: false, error: label('network') };
  }
}
