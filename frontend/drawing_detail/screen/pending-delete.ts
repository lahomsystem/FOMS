/** 전달 대기 도면의 빨간 X. 저장해 둔 도면을 지운다. */
import { reasonText } from '../../shell/api';
import { startOnce } from '../cards/start-once';

async function remove(orderId: number, sheetId: string): Promise<void> {
  try {
    const response = await fetch(`/api/orders/${orderId}/drawing-wizard/pending/${encodeURIComponent(sheetId)}`, {
      method: 'DELETE', headers: { Accept: 'application/json' },
    });
    const answer = await response.json().catch(() => null) as { success?: boolean; message?: unknown } | null;
    // 남은 도면의 차례와 장수도 바뀌므로 화면을 새로 읽는다.
    if (response.ok && answer?.success) window.location.reload();
    else window.alert(reasonText(answer?.message) || '삭제하지 못했습니다.');
  } catch {
    window.alert('삭제 중 오류가 발생했습니다.');
  }
}

/**
 * X 는 누르면 크게 열리는 도면 안에 있다. 도면이 열리지 않게 먼저 듣고 막는다.
 *
 * 탭에서 처음 연 상세 화면의 주문 번호로 지운다. 셸로 다른 주문에 옮겨 가서 눌러도 그렇다.
 */
export function startPendingDelete(orderId: number): void {
  startOnce('__DW_PENDING_DEL_BOUND', () => {
    document.addEventListener('click', (event) => { // perf-ok: 위 표시로 탭마다 한 번만 묶는다
      const button = event.target instanceof Element ? event.target.closest('.dw-pending-del') : null;
      if (!button) return;
      event.stopPropagation();
      event.preventDefault();
      const sheetId = button.getAttribute('data-sheet-id');
      if (sheetId && window.confirm('저장된 도면을 삭제할까요? 되돌릴 수 없습니다.')) void remove(orderId, sheetId);
    }, true);
  });
}
