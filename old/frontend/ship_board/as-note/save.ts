/** 출고 한 줄의 값을 서버에 저장한다. */

import { reasonText } from '../../shell/api';

interface SaveReply {
  success?: boolean;
  error?: string;
  message?: string;
}

function newKey(): string {
  return `as-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/** 저장하지 못한 까닭을 돌려준다. 저장했으면 빈 글이다. */
export async function saveShipment(orderId: string, body: object): Promise<string> {
  try {
    const response = await fetch(`/api/erp/shipment/update/${encodeURIComponent(orderId)}`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey() },
      body: JSON.stringify(body),
    });
    const reply = await response.json().catch(() => null) as SaveReply | null;
    if (response.status === 403) return '고칠 권한이 없어요';
    if (response.ok && reply?.success) return '';
    return reply?.message || reasonText(reply?.error) || '저장하지 못했어요';
  } catch {
    return '인터넷 연결을 확인해 주세요';
  }
}
