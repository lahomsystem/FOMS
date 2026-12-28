/** 끝낸 처리를 되돌리는 단추. 되돌릴 수 있는지와 막는 까닭은 서버가 정한다. */
import { kept } from './lib/kept';
import { plainSave } from './lib/plain-save';
import type { Answer } from './lib/plain-save';

const ASK: Record<string, string | undefined> = {
  start: '시공 시작을 취소할까요?\n시작하기 전으로 돌아갑니다. 올린 사진은 그대로 남습니다.',
  visit: '오늘 시공 끝을 취소할까요?\n시공중으로 돌아갑니다. 올린 사진과 서명은 그대로 남습니다.',
  complete: '시공 완료를 취소할까요?\n시공중으로 돌아가고, 완료 알림을 받은 곳에도 취소했다고 알립니다. 올린 사진과 서명은 그대로 남습니다.',
  fail: '시공 불가를 취소할까요?\n시공중으로 돌아가고, 바꾼 시공일도 원래대로 돌아옵니다.',
  as: 'AS 접수를 취소할까요?\nAS를 접수하기 전으로 돌아갑니다.',
  as_again: '추가AS 접수를 취소할까요?\n추가AS를 접수하기 전으로 돌아갑니다.',
};
const FAIL = '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
/** 보내는 중인지. 답이 오기 전에 화면을 떠났다 돌아와도 두 번 보내지 않는다. */
const state = kept('constructionHomeUndo', { busy: false });

function post(orderId: string, undoId: string): Promise<Answer> {
  const key = `cons-undo-${orderId}-${undoId}`;
  return plainSave(`/api/orders/${encodeURIComponent(orderId)}/construction/undo`, {
    method: 'POST',
    headers: { 'Idempotency-Key': key },
    body: { undo_id: undoId, idempotency_key: key },
    unreadable: FAIL,
  });
}

async function undo(button: HTMLButtonElement): Promise<void> {
  const { consUndo: orderId, undoId, undoAction } = button.dataset;
  if (!orderId || !undoId || state.busy) return;
  if (!window.confirm(ASK[undoAction ?? ''] || '취소할까요?')) return;
  state.busy = true;
  button.disabled = true;
  const answer = await post(orderId, undoId);
  if (answer.success) {
    window.location.reload();
    return;
  }
  state.busy = false;
  button.disabled = false;
  window.alert(answer.message || answer.error || FAIL);
}

/** 누름을 여기서 멈추지 않는다. 휴대폰 목록의 단추는 문서에서 듣는 진동도 함께 울려야 한다. */
export function bindUndo(root: HTMLElement): void {
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLButtonElement>('[data-cons-undo]');
    if (!button) return;
    event.preventDefault();
    void undo(button);
  });
}
