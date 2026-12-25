/** 희망일을 시공일로 정하고, 5초 안에는 되돌리게 한다. */
import { reasonText } from '../../shell/api';
import type { Hope } from './chip';
import { mdDow, ro } from './chip';
import { toast } from './notice';

const UNDO_MS = 5000;
const NOTICE_MS = 5000;
/** 알림을 읽을 틈을 주고 화면을 새로 연다. */
const RELOAD_MS = 1500;

interface Pending {
  hope: Hope;
  date: string;
  time: string;
  chip: Element;
  timer: number;
}

interface Reply {
  success?: boolean;
  data?: { date?: string; time?: string } | null;
  error?: string;
  message?: string;
}

/** 5초를 기다리는 한 건. 화면을 옮겨도 보내기는 그대로 한다. */
let pending: Pending | null = null;

const dayAndTime = (date = '', time = ''): string => ro(`${mdDow(date)}${time ? ` ${time}` : ''}`);

const reloadSoon = (): void => void window.setTimeout(() => window.location.reload(), RELOAD_MS);

function post(path: string, body: string, keepalive?: boolean): Promise<Response> {
  return fetch(`/api/erp/shipment/partner-requests/${path}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body,
    keepalive,
  });
}

/** 기다리던 건을 꺼내고 기다리기를 그만둔다. */
function takePending(): Pending | null {
  const job = pending;
  if (job) window.clearTimeout(job.timer);
  window.removeEventListener('pagehide', sendOnLeave);
  pending = null;
  return job;
}

const sendConfirm = ({ hope, date, time }: Pending): Promise<Response> => (
  post(`${encodeURIComponent(hope.id)}/confirm`, JSON.stringify({ date, time }), true)
);

/** 페이지를 닫거나 새로 열면 답을 기다릴 수 없으므로 보내기만 한다. */
function sendOnLeave(): void {
  const job = takePending();
  if (job) void sendConfirm(job);
}

async function flush(): Promise<void> {
  const job = takePending();
  if (!job) return;
  const { hope, chip } = job;
  try {
    const response = await sendConfirm(job);
    const reply = await response.json() as Reply | null;
    if (reply?.success === true) {
      toast(`#${hope.id} ${hope.name} 시공일을 ${dayAndTime(reply.data?.date, reply.data?.time)} 정했어요. ${hope.partner}에 알림이 갔어요.`);
      reloadSoon();
      return;
    }
    chip.classList.remove('is-saving');
    toast(reasonText(reply?.error) || reply?.message || '시공일을 저장하지 못했어요.', { ms: NOTICE_MS });
    if (response.status === 409) reloadSoon();
  } catch {
    chip.classList.remove('is-saving');
    toast('시공일을 저장하지 못했어요. 인터넷 연결을 확인해 주세요.', { ms: NOTICE_MS });
  }
}

function undo(): void {
  const job = takePending();
  if (!job) return;
  job.chip.classList.remove('is-saving');
  toast('되돌렸어요. 저장하지 않았어요.', { ms: 2500 });
}

/** 5초 뒤에 저장한다. 앞서 기다리던 건은 바로 보낸다. */
export function schedule(chip: Element, hope: Hope, date: string, time: string): void {
  void flush();
  chip.classList.add('is-saving');
  pending = { hope, date, time, chip, timer: window.setTimeout(() => void flush(), UNDO_MS) };
  window.addEventListener('pagehide', sendOnLeave);
  toast(`#${hope.id} ${hope.name} 시공일을 ${dayAndTime(date, time)} 정해요 · 5초 뒤 저장`, { onUndo: undo });
}

/** 정한 시공일을 지워 확정 대기로 돌린다. 협력사에 취소 알림이 바로 가므로 묻고 보낸다. */
export async function revert(button: HTMLButtonElement): Promise<void> {
  const id = button.getAttribute('data-prb-revert') ?? '';
  const order = `#${id} ${button.getAttribute('data-name') ?? ''} 시공일`;
  const when = button.getAttribute('data-when') ?? '';
  if (button.disabled || !window.confirm(`${order}(${when})을 지우고 확정 대기로 돌릴까요?\n협력사에 시공일 취소 알림이 가요.`)) return;
  button.disabled = true;
  try {
    const response = await post(`${encodeURIComponent(id)}/revert`, '{}');
    const reply = await response.json() as Reply | null;
    if (reply?.success === true) {
      toast(`${order}을 지웠어요. 다시 확정 대기예요.`);
      reloadSoon();
      return;
    }
    button.disabled = false;
    toast(reasonText(reply?.error) || reply?.message || '되돌리지 못했어요.', { ms: NOTICE_MS });
  } catch {
    button.disabled = false;
    toast('되돌리지 못했어요. 인터넷 연결을 확인해 주세요.', { ms: NOTICE_MS });
  }
}
