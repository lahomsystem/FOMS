/** 지금 도면을 모두 도면방과 담당자 개인방으로 보낸다. 글과 파일은 서버가 모은다. */
import { reasonText } from '../../shell/api';
import { notify } from './notice';
import type { Detail } from './page';
import { postJson } from './upload';

interface Answer {
  success?: boolean;
  message?: unknown;
  error?: unknown;
  files_count?: number;
  /** 담당자 개인방까지 나갔는지. */
  manager_room_sent?: boolean;
}

interface Extra {
  change_note?: string;
  allow_without_manager_room?: true;
}

const NO_MANAGER = '\n\n담당자를 먼저 넣으려면 [취소], 도면방에만 보내려면 [확인]을 눌러주세요.';

async function push(orderId: number, extra: Extra): Promise<Answer> {
  const response = await postJson('/api/channel/push-manual', { order_id: orderId, push_kind: 'drawing_room', ...extra });
  return await response.json() as Answer;
}

/** 보내다가 서버가 물으면 직원에게 물어 다시 보낸다. 그만두면 null 이다. */
async function pushAsking(orderId: number): Promise<Answer | null> {
  let answer = await push(orderId, {});
  let allow: Extra = {};
  if (!answer.success && answer.error === 'manager_room_unresolved') {
    if (!window.confirm((reasonText(answer.message) || '담당자 개인방으로는 도면이 가지 않습니다.') + NO_MANAGER)) return null;
    allow = { allow_without_manager_room: true };
    answer = await push(orderId, allow);
  }
  // 전에 보낸 적이 있는지는 서버가 안다. 다시 보내는 것이면 무엇이 바뀌었는지 적어 달라고 한다.
  if (answer.success || !reasonText(answer.message).includes('재전송 시 변경 내용')) return answer;
  const note = (window.prompt('이번 재전송의 변경 내용을 입력해주세요. (1~500자)') || '').trim();
  return note ? push(orderId, { change_note: note, ...allow }) : null;
}

function tell({ success, message, error, files_count: count, manager_room_sent: isManagerSent }: Answer): void {
  const text = reasonText(message);
  if (!success) notify(text || reasonText(error) || '도면방 PUSH 실패', 'error');
  else if (isManagerSent) notify(`도면방과 담당자 개인방으로 도면 ${count || 0}장을 보냈습니다.`, 'success');
  else if (text) notify(text, 'warning');
  else notify(`도면방으로 도면 ${count || 0}장을 보냈습니다.`, 'success');
}

export async function pushToRoom({ orderId, drawings }: Detail, button: HTMLButtonElement): Promise<void> {
  if (!drawings.length) {
    notify('전달된 도면이 없습니다. 도면을 먼저 전달해주세요.', 'error');
    return;
  }
  if (!window.confirm(`현재 전달본 도면 ${drawings.length}장을 도면방과 담당자 개인방으로 보냅니다. 진행할까요?`)) return;
  button.disabled = true;
  try {
    const answer = await pushAsking(orderId);
    if (answer) tell(answer);
  } catch (error) {
    console.error(error);
    notify('도면방 PUSH 중 오류가 발생했습니다.', 'error');
  }
  button.disabled = false;
}
