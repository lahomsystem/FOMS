/** 가까운 일정에 이은 것을 바꾸거나 푼다. */
import { buildAsDashboardUrl } from './config';
import { getDateFieldSaveState, saveDateField } from './date-fields';
import { failureText, postJson, succeeded, type JsonAnswer } from './json-answer';
import { closestOf } from './listen';
import { getDateInputsForOrder } from './orders';
import { errorText, showFeedback } from './state';

const FAILED = '기준 일정 처리에 실패했습니다.';
const CONFIRM_UNLINK = '기준 일정 연결을 해제할까요? 출고 일정에 넣어 바뀐 방문일과 담당은 매칭 전으로 되돌립니다(그 뒤 직접 바꾼 값은 그대로 둡니다).';

export function postScheduleLink(asOrderId: string, body: object): Promise<JsonAnswer> {
  return postJson(`/api/orders/${encodeURIComponent(asOrderId)}/as/schedule-link`, body);
}

/** 이은 것을 푼다. 직접 바꾼 방문일을 그대로 두었으면 서버가 알려 주는 글을 보여 준다. */
export async function unlinkSchedule(asOrderId: string, failed: string): Promise<void> {
  const answer = await postScheduleLink(asOrderId, { action: 'unlink' });
  if (!succeeded(answer)) throw new Error(failureText(answer, failed));
  if (answer.data.message) window.alert(answer.data.message);
}

/** 방문일은 날짜 칸을 고쳤을 때와 같은 길로 저장한다. 그래야 기록에도 방문일 확정이 남는다. */
async function moveVisitDate(orderId: string, newDate: string): Promise<void> {
  const input = getDateInputsForOrder(orderId, 'as_visit_date')[0];
  if (!input) throw new Error('방문일 입력을 찾을 수 없습니다. 새로고침 후 다시 시도해주세요.');
  // 저장된 값은 처음 물어볼 때의 칸 값으로 정해진다. 값을 먼저 바꾸면 바뀐 것이 없다고 보고 저장하지 않는다.
  getDateFieldSaveState(input);
  input.value = newDate;
  await saveDateField(input, { silent: true });
}

/** 새 일정으로 맞춘다. */
async function relink(orderId: string, newDate: string): Promise<void> {
  if (!newDate) throw new Error('기준 주문의 새 일정을 알 수 없습니다.');
  await moveVisitDate(orderId, newDate);
  await sendAction(orderId, 'relink');
}

async function sendAction(orderId: string, action: 'relink' | 'ack'): Promise<void> {
  const answer = await postScheduleLink(orderId, { action });
  if (!succeeded(answer)) throw new Error(failureText(answer, FAILED));
}

/** 누른 단추가 할 일. 확인 창에서 그만두면 null 이다. */
function driftWork(button: HTMLElement, orderId: string): (() => Promise<void>) | null {
  const newDate = button.dataset.refCurrentDate || '';
  if (button.classList.contains('js-as-drift-relink')) {
    const overwrites = button.dataset.driftState === 'both_moved';
    const question = `AS 방문일이 따로 변경돼 있습니다. 기준 주문의 새 일정(${newDate})으로 덮어쓸까요?`;
    return overwrites && !window.confirm(question) ? null : () => relink(orderId, newDate);
  }
  if (button.classList.contains('js-as-drift-unlink')) {
    return window.confirm(CONFIRM_UNLINK) ? () => unlinkSchedule(orderId, FAILED) : null;
  }
  return () => sendAction(orderId, 'ack');
}

/** 기준 일정이 바뀌었다는 줄의 단추 셋. 끝나면 목록을 다시 받아 알림 띠까지 새로 그린다. */
export async function onDriftClick(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.js-as-drift-relink, .js-as-drift-ack, .js-as-drift-unlink');
  if (!button) return;
  e.stopPropagation();
  e.preventDefault();
  const orderId = button.dataset.asOrderId;
  const work = orderId ? driftWork(button, orderId) : null;
  if (!orderId || !work) return;
  button.disabled = true;
  try {
    await work();
    window.location.href = buildAsDashboardUrl({ focus_order: orderId });
  } catch (error) {
    button.disabled = false;
    showFeedback(errorText(error) || '기준 일정 처리 중 오류가 발생했습니다.', true);
  }
}
