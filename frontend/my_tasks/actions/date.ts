/** 날짜 미정 줄에서 고른 시공일을 한 번 더 묻고 저장한다. */
import { html } from '../../shell/html';
import { currentBoard, refreshBoard } from '../lib/board';
import { dayText } from '../lib/text';
import { type Answer, type Fields, send } from './call';
import { makeDialog, onSubmit, openDialog, questionBody, submit } from './dialog';
import { hideNotice, showNotice } from './notice';


function saveDay(id: number, day: string): Promise<Answer> {
  // 시각을 함께 보내면 적어 둔 시공 시간이 지워질 수 있어 날짜만 보낸다.
  return send(`/api/orders/${id}/construction-schedule`, { date: day });
}

/** 확정된 주문의 날짜를 바꾸면 까닭을 고르는 공용 창이 이어서 뜬다. */
function askReason(id: number, { data }: Fields): void {
  const saved = data as { change_reason_required?: boolean; change_set?: unknown } | null | undefined;
  if (!saved?.change_reason_required || !saved.change_set) return;
  hideNotice();
  const detail = { orderId: id, changeSet: saved.change_set, mode: 'full' };
  document.dispatchEvent(new CustomEvent('foms:change-reason-required', { detail }));
}

export function askDay(input: HTMLInputElement): void {
  const { value: day, min } = input;
  if (!day) return;
  input.value = '';
  if (day < min) {
    showNotice('지난 날은 고를 수 없습니다.');
    return;
  }
  const id = Number(input.dataset.mytaskId);
  const row = currentBoard().data?.undated.find((one) => one.id === id && one.can_set);
  if (!row) {
    void refreshBoard();
    return;
  }
  const what = `시공일을 ${dayText(day)}로`;
  const dialog = makeDialog({
    size: 'modal-sm',
    body: questionBody(`${row.name} 고객 ${what} 저장할까요?`),
    submit: html`<button type="button" class="btn btn-primary" data-first data-mytask-submit>저장</button>`,
  });
  onSubmit(dialog, async () => {
    const answer = await submit(dialog, () => saveDay(id, day), `${row.name} ${what} 저장했습니다.`);
    if (answer?.ok) askReason(id, answer.fields);
  });
  openDialog(dialog, input);
}
