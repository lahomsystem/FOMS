/** 시공일이 없는 줄에서 고른 시공일을 한 번 더 묻고 저장한다. */
import { html } from '../../shell/html';
import { buildOf, refreshBoard } from '../lib/board';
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
  const row = buildOf(id);
  if (!row?.can_set) {
    void refreshBoard();
    return;
  }
  const what = `시공일을 ${dayText(day)}로`;
  const dialog = makeDialog({
    size: 'modal-sm',
    body: questionBody(`${row.name} 고객 ${what} 저장할까요?`),
    submit: html`<button type="button" class="btn btn-primary" data-first data-mytask-submit>저장</button>`,
  });
  let isSaved = false;
  onSubmit(dialog, async () => {
    const save = async (): Promise<Answer> => {
      const saved = await saveDay(id, day);
      isSaved = saved.ok;
      return saved;
    };
    const answer = await submit(dialog, save, `${row.name} ${what} 저장했습니다.`);
    if (answer?.ok) askReason(id, answer.fields);
  });
  openDialog(dialog, input);
  // 창이 닫히면 날짜 칸으로 돌아가는데, 그 칸에 있는 동안은 목록을 다시 그리지 않는다. 저장했으면 칸을 떠나야 줄이 옮겨 간다.
  dialog.addEventListener('hidden.bs.modal', () => {
    if (isSaved) input.blur();
  });
}
