/** 완료 주문의 AS 도면을 채널톡 도면방으로 보낸다. 서버가 본문 앞에 [AS] 를 붙이고 담당 영업 개인방에도 함께 보낸다. */
import { postJson, type Refusal } from '../customer/dom';

interface PushBody {
  order_id: number;
  push_kind: 'drawing_room';
  as_drawing: true;
  allow_without_manager_room?: true;
  change_note?: string;
}

interface Pushed {
  status: number;
  data: Refusal;
}

type Toast = (text: string, options?: { error: true }) => void;

interface SendOptions {
  /** 부르는 쪽이 이미 물어봤으면 켠다. */
  skipConfirm?: boolean;
  /** 없으면 브라우저 알림 창으로 알린다. */
  toast?: Toast;
}

async function post(body: PushBody): Promise<Pushed> {
  const { status, data, thrown } = await postJson<Refusal>('/api/channel/push-manual', body);
  return { status, data: thrown ? { success: false, message: '인터넷 연결을 확인해 주세요.' } : data || {} };
}

function say(toast: Toast | undefined, text: string, isError: boolean): void {
  if (typeof toast === 'function') { toast(text, isError ? { error: true } : undefined); return; }
  window.alert(text);
}

function isRoomMissing({ status, data }: Pushed): boolean {
  return status === 409 && data.error === 'manager_room_unresolved';
}

/** 서버는 이미 보낸 도면을 까닭 없이 다시 보내지 않는다. */
function isSentBefore({ status, data }: Pushed): boolean {
  return status === 400 && /재전송/.test(String(data.message || ''));
}

function askReason(): string {
  const note = window.prompt('이미 보낸 AS 도면이에요. 다시 보내는 까닭을 적어 주세요. (예: 손잡이 위치 고침)', '');
  return (note || '').trim().slice(0, 500);
}

/** 서버가 되물으면 직원에게 물어 다시 보낸다. 직원이 그만두면 null 이다. */
async function push(first: PushBody): Promise<Pushed | null> {
  let body = first;
  let answer = await post(body);
  if (isRoomMissing(answer)) {
    if (!window.confirm(`${String(answer.data.message || '담당자 개인방을 찾지 못했어요.')}\n공용 도면방에만 보낼까요?`)) return null;
    body = { ...body, allow_without_manager_room: true };
    answer = await post(body);
  }
  if (isSentBefore(answer)) {
    const reason = askReason();
    if (!reason) return null;
    answer = await post({ ...body, change_note: reason });
  }
  return answer;
}

/** 보냈으면 참이다. 직원이 그만두었거나 보내지 못했으면 거짓이다. */
export async function send(orderId: number | string, options?: SendOptions | null): Promise<boolean> {
  const { skipConfirm, toast } = options || {};
  if (!skipConfirm && !window.confirm('채널톡 도면방에 [AS] AS 도면을 보내요.\n담당 영업 개인방에도 같이 가요.')) return false;
  const answer = await push({ order_id: Number(orderId), push_kind: 'drawing_room', as_drawing: true });
  if (!answer) return false;
  const { success, message, error } = answer.data;
  if (!success) {
    say(toast, String(message || error || '도면방에 보내지 못했어요.'), true);
    return false;
  }
  say(toast, String(message || '도면방에 [AS] AS 도면을 보냈어요.'), false);
  return true;
}
