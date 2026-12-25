/** 고친 칸을 저장하고 칸에 결과를 적는다. */

import { persistManualRows } from './manual-rows';

/** 고치는 칸과 그 줄에서 읽은 것. `current` 는 고치기 전에 보이던 글이다. */
export type EditedCell = {
  cell: HTMLElement; row: HTMLElement; field: string; orderId: string; isErp: boolean; isManual: boolean; current: string;
};
type Answer = { success?: boolean; message?: string; error?: string };

const TIMEOUT_MS = 45000;

function buildSavePayload({ field, orderId, isErp }: EditedCell, value: string): { url: string; body: object } {
  if (field === 'manager' && !isErp) {
    return { url: '/api/update_order_field', body: { order_id: parseInt(orderId, 10), field: 'manager_name', value } };
  }
  return { url: '/api/erp/measurement/update/' + orderId, body: { field, value } };
}

async function send(edited: EditedCell, value: string): Promise<Answer> {
  const { url, body } = buildSavePayload(edited, value);
  const controller = new AbortController();
  const timer = window.setTimeout(() => { controller.abort(); }, TIMEOUT_MS);
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      signal: controller.signal,
      body: JSON.stringify(body)
    });
    if ((response.headers.get('Content-Type') || '').includes('application/json')) return await response.json() as Answer;
    return { success: false, error: response.status === 404 ? 'API 경로를 확인해 주세요.' : '저장 실패' };
  } finally {
    window.clearTimeout(timer);
  }
}

/** 담당자를 바꿨으면 줄에도 적고 다시 줄을 세운다. */
function showSaved({ cell, row, field }: EditedCell, value: string, resort: (row: HTMLElement) => void): void {
  cell.textContent = value || '-';
  if (field !== 'manager') return;
  row.dataset.manager = value;
  resort(row);
}

/** 달라진 것이 없거나 보내지 못했으면 `putBack` 으로 칸을 되돌린다. 손으로 넣은 줄은 브라우저에만 남긴다. */
export async function saveCell(
  edited: EditedCell, value: string, putBack: () => void, resort: (row: HTMLElement) => void
): Promise<void> {
  const { cell, current, isManual } = edited;
  if (value === (current === '-' ? '' : current)) {
    putBack();
    return;
  }
  if (isManual) {
    showSaved(edited, value, resort);
    persistManualRows();
    return;
  }

  cell.textContent = '저장 중...';
  try {
    const answer = await send(edited, value);
    if (answer.success) {
      showSaved(edited, value, resort);
      return;
    }
    cell.textContent = current || '-';
    console.warn('저장 실패:', answer.message || answer.error);
  } catch (error) {
    putBack();
    if (error instanceof Error && error.name === 'AbortError') {
      window.alert('저장 요청 시간이 초과되었습니다. 네트워크 또는 서버 상태를 확인해 주세요.');
    } else {
      console.warn('저장 중 오류:', error);
    }
  }
}
