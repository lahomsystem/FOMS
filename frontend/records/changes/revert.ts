/** 고친 것을 되돌리는 창. 까닭을 적어야 되돌릴 수 있다. */
import { html, setHtml } from '../../shell/html';
import { hideModal, showModal } from '../../shell/shared-scripts';
import { need } from '../need';
import type { ChangeEvent } from './card';

const DIALOG = '#revertModal';
const REASON = '#revert-reason';

export function openRevert(event: ChangeEvent): void {
  setHtml(need(document, '#revert-event-info'), html`
    <div class="card">
      <div class="card-body">
        <div class="mb-2"><strong>변경 내용: </strong>${event.what_label}</div>
        <div class="event-change">${event.how_text}</div>
      </div>
    </div>
  `);
  need<HTMLTextAreaElement>(document, REASON).value = '';
  showModal(need(document, DIALOG));
}

export async function revert(event: ChangeEvent, onDone: () => void): Promise<void> {
  const reason = need<HTMLTextAreaElement>(document, REASON).value.trim();
  if (!reason) {
    window.alert('되돌리기 사유를 입력해주세요.');
    return;
  }
  if (!window.confirm('정말 이 변경을 되돌리시겠습니까?')) return;
  try {
    const answer = await sendRevert(event, reason);
    if (!answer.success) {
      window.alert(`되돌리기 실패: ${answer.message}`);
      return;
    }
    window.alert('✓ 변경이 성공적으로 되돌려졌습니다.');
    hideModal(need(document, DIALOG));
    onDone();
  } catch (error) {
    window.alert(`네트워크 오류: ${(error as Error).message}`);
    console.error('되돌리기 오류:', error);
  }
}

async function sendRevert(event: ChangeEvent, reason: string): Promise<{ success?: boolean; message?: string }> {
  const response = await fetch(`/api/orders/${event.order_id}/change-events/${event.id}/compensate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ reason }),
  });
  return await response.json() as { success?: boolean; message?: string };
}
