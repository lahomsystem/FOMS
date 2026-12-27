/** 시공일이 바뀐 주문의 표시를 [확인]으로 지운다. */
import { reasonText } from '../../shell/api';
import { listenOnDocument } from '../lib/listen';
import { jumpToAddressed, onChipClick } from './jump';

const ACK_BTN = '.js-shipment-change-ack';
const MARKER = '[data-shipment-change]';
const CHIP = '[data-shipment-change-chip]';
const BANNER = '[data-shipment-change-banner]';
const COUNT = '[data-shipment-change-count]';

interface AckReply {
  success?: boolean;
  error?: string;
  message?: string;
  /** 알림 띠의 수를 얼마나 바꿀지. 이미 확인한 것이면 0 이다. */
  banner_count_hint?: unknown;
}

const messageSlot = (button: Element): Element | null | undefined => button.closest(MARKER)?.querySelector('.erp-ship-change__msg');

function showFailure(button: Element, message: string): void {
  const slot = messageSlot(button);
  if (slot) slot.textContent = message;
  else window.alert(message);
}

/** 오류 화면이나 빈 답이 와도 던지지 않고 까닭을 적어 돌려준다. */
async function parseResponse(response: Response): Promise<AckReply> {
  const text = await response.text();
  const refused = { success: false, error: response.ok ? '서버 응답 형식 오류' : `HTTP ${response.status}` };
  try {
    const reply: unknown = JSON.parse(text);
    return reply && typeof reply === 'object' ? reply : refused;
  } catch {
    return refused;
  }
}

function removeMarkers(orderId: string): void {
  for (const marker of document.querySelectorAll(`${MARKER}[data-order-id="${orderId}"]`)) marker.remove();
}

/** 알림 띠에서 그 주문을 빼고 수를 고친다. 남은 것이 없으면 띠를 없앤다. */
function updateBanner(orderId: string, delta: unknown): void {
  const banner = document.querySelector(BANNER);
  if (!banner) return;
  for (const chip of banner.querySelectorAll(`${CHIP}[data-order-id="${orderId}"]`)) chip.remove();
  const count = banner.querySelector(COUNT);
  const left = (parseInt(count?.textContent ?? '', 10) || 0) + (typeof delta === 'number' ? delta : 0);
  if (left <= 0) banner.remove();
  else if (count) count.textContent = String(left);
}

async function onAckClick(button: HTMLButtonElement): Promise<void> {
  const orderId = button.getAttribute('data-order-id');
  if (!orderId || button.disabled) return;
  const slot = messageSlot(button);
  if (slot) slot.textContent = '';
  button.disabled = true;
  try {
    const reply = await parseResponse(await fetch(`/api/orders/${encodeURIComponent(orderId)}/shipment/change-ack`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }));
    if (reply.success) {
      updateBanner(orderId, reply.banner_count_hint);
      removeMarkers(orderId);
      return;
    }
    button.disabled = false;
    showFailure(button, `확인 실패: ${reasonText(reply.error) || reply.message || '확인 처리 실패'}`);
  } catch (error) {
    button.disabled = false;
    console.error('시공일이 바뀐 것을 확인하지 못했습니다.', error);
    showFailure(button, '확인 실패: 네트워크 오류');
  }
}

function onClick(event: Event): void {
  if (!(event.target instanceof Element)) return;
  const chip = event.target.closest(CHIP);
  if (chip) {
    onChipClick(event, chip);
    return;
  }
  const button = event.target.closest<HTMLButtonElement>(ACK_BTN);
  if (button) void onAckClick(button);
}

export function startChangeAlert(root: HTMLElement): void {
  listenOnDocument(root, { click: onClick });
  jumpToAddressed();
}
