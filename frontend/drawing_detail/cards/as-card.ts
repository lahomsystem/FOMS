/** AS 도면 카드(#dw-as-card)를 찾고, 잠그고, 안내를 적고, 서버에 부탁한다. */
import { askServer, refusalOf } from './server';

/** AS 도면을 시작했을 때 서버가 알려 주는 것. */
interface Started {
  /** 이번에 AS 접수까지 함께 했다. */
  registered_as?: boolean;
  /** 방금 만든 AS 접수 기록. */
  reception_log_id?: number | string | null;
}

export type Done = { ok: true; data: Started } | { ok: false; message: string };

export const card = (): HTMLElement | null => document.getElementById('dw-as-card');

/** 카드의 주문 번호. 다른 화면으로 옮겨 카드가 없으면 null 이다. */
export function orderId(): string | null {
  const shown = card();
  return shown && (shown.getAttribute('data-order-id') || '');
}

/** 이 주문의 주소 앞부분. 카드가 없으면 빈 글이다. */
export function base(): string {
  const id = orderId();
  return id === null ? '' : `/api/orders/${encodeURIComponent(id)}`;
}

/** 카드 아래에 안내를 적는다. 글이 비었으면 감춘다. */
export function setStatus(text: string, isGood: boolean): void {
  const line = card()?.querySelector('[data-dw-as-status]');
  if (!line) return;
  line.textContent = text;
  line.classList.toggle('d-none', !text);
  line.classList.toggle('text-success', isGood);
  line.classList.toggle('text-danger', !isGood);
}

/** 저장하는 동안 카드 단추를 모두 잠근다. 두 번 눌러도 한 번만 간다. 원래 잠겨 있던 단추는 풀 때도 그대로 둔다. */
export function lock(isOn: boolean): void {
  card()?.querySelectorAll('button').forEach((button) => {
    if (isOn && !button.disabled) {
      button.disabled = true;
      button.setAttribute('data-dw-as-locked', '1');
    }
    if (!isOn && button.hasAttribute('data-dw-as-locked')) {
      button.disabled = false;
      button.removeAttribute('data-dw-as-locked');
    }
  });
}

/** 안내를 읽을 틈을 주고 화면을 새로 읽는다. */
export function reloadSoon(ms: number): void {
  window.setTimeout(() => window.location.reload(), ms || 600);
}

export async function post(url: string, body: object): Promise<Done> {
  const answer = await askServer<Started & { data?: Started | null }>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
  const message = refusalOf(answer, '인터넷 연결을 확인해 주세요.', '저장하지 못했어요. 잠시 뒤 다시 해 주세요.');
  if (message) return { ok: false, message };
  return { ok: true, data: answer.body?.data || answer.body || {} };
}

/** 채널톡 AS방에 접수를 올린다. */
export const pushChannel = (id: string): Promise<Done> => post('/api/channel/push-manual', { order_id: Number(id || 0), push_kind: 'as' });
