/** 관리 시트의 `시트 전달`. 저장만 해 둔 시트를 담당자에게 보낸다. */
import { reasonText } from '../../shell/api';
import { ask } from '../../shell/hub';

type FixSend = NonNullable<Window['FomsFixSend']>;
type FixAnswer = Awaited<ReturnType<FixSend['post']>>;

interface PendingAnswer {
  success?: boolean;
  /** 서버가 되물었을 때 그만두었다. */
  cancelled?: boolean;
  message?: unknown;
  data?: { message?: string } | null;
}

/** 펜으로 적은 최종 도면이 빠지는 전달이면 묻고 보낸다. */
interface PenFinal {
  send(post: (body: object) => Promise<PendingAnswer | null>, body: object): Promise<PendingAnswer | null>;
}

export const SEND_BUTTON = '[data-foms-drawing-transfer]';
const QUESTION = '전달 대기 중인 저장 시트를 담당자에게 전달할까요?';
const BROKEN = '전달 중 오류가 발생했습니다.';

function sendUrl(orderId: string): string {
  return `/api/orders/${encodeURIComponent(orderId)}/drawing-wizard/transfer-pending`;
}

function logFailure(error: unknown): void {
  console.error('[tablet-drawing-gallery] 시트 전달 실패', error);
}

/** 메모 칸 아래의 글 자리. 메모 칸이 없는 시트에는 이것도 없다. */
function fixPart<T extends HTMLElement>(name: string): T | null {
  return document.querySelector('[data-foms-drawing-fix-box]')?.querySelector<T>(`[data-foms-drawing-fix-${name}]`) ?? null;
}

/** 공장에 남길 메모. 비었으면 적으라고 알리고 그 칸으로 데려간다. */
function readNote(): string {
  const box = fixPart<HTMLTextAreaElement>('note');
  const error = fixPart('error');
  const note = box?.value.trim() ?? '';
  if (error) error.hidden = Boolean(note);
  if (!note) box?.focus();
  return note;
}

/** 보내기 전에 한 번 묻는다. 서버가 미리 셈한 '바뀐 도면' 줄이 있으면 함께 보인다. */
function askFirst(fixSend: FixSend, orderId: string, button: Element): ReturnType<FixSend['gate']> {
  const sheets = (button.getAttribute('data-foms-fix-sheets') || '').split(',').filter(Boolean);
  const plan = { sheets, mode: button.getAttribute('data-foms-fix-mode') || '' };
  const words: Parameters<FixSend['gate']>[2] = ({ changed_line: changed }) => [changed, fixSend.HOTFIX_TEXT].filter(Boolean).join('\n\n');
  return fixSend.gate(orderId, plan, words, null, QUESTION);
}

/** 생산으로 넘어간 주문의 시트를 보낸다. 메모를 꼭 받고, 안 된 까닭은 시트 안에 적는다. */
async function sendFix(fixSend: FixSend, orderId: string, button: HTMLButtonElement): Promise<void> {
  const message = fixPart('msg');
  if (message) message.hidden = true;
  const note = readNote();
  if (!note) return;
  const asked = await askFirst(fixSend, orderId, button);
  if (!asked.ok) return;
  button.disabled = true;
  let answer: FixAnswer;
  try {
    answer = await fixSend.post(sendUrl(orderId), { note, ack_worked: asked.ack.idents, ack_order_made: asked.ack.orderMade });
  } catch (error) {
    logFailure(error);
    answer = { success: false, message: BROKEN };
  }
  if (answer.success) {
    window.location.reload();
    return;
  }
  button.disabled = false;
  if (!message || answer.cancelled) return;
  message.textContent = reasonText(answer.error) || reasonText(answer.message);
  message.hidden = !message.textContent;
}

async function postPending(orderId: string, body: object): Promise<PendingAnswer | null> {
  const response = await fetch(sendUrl(orderId), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  return await response.json() as PendingAnswer | null;
}

/** 아직 생산으로 넘어가지 않은 주문의 시트를 보낸다. 바꿀 도면을 적지 않으면 서버가 같은 시트의 옛 도면만 바꾼다. */
async function sendPending(orderId: string | null, button: HTMLButtonElement): Promise<void> {
  if (!orderId || !window.confirm(QUESTION)) return;
  button.disabled = true;
  try {
    const post = (body: object): Promise<PendingAnswer | null> => postPending(orderId, body);
    const answer = await (ask<PenFinal>('FomsPenFinal')?.send(post, { note: '' }) ?? post({ note: '' }));
    if (answer?.success) {
      window.alert(answer.data?.message || '전달되었습니다.');
      window.location.reload();
      return;
    }
    button.disabled = false;
    if (answer?.cancelled) return;
    window.alert('오류: ' + (reasonText(answer?.message) || '전달 실패'));
  } catch (error) {
    button.disabled = false;
    logFailure(error);
    window.alert(BROKEN);
  }
}

export function sendSheets(button: HTMLButtonElement): Promise<void> {
  const orderId = button.getAttribute('data-order-id');
  const fixSend = button.hasAttribute('data-foms-drawing-fix') ? ask<FixSend>('FomsFixSend') : null;
  return fixSend ? sendFix(fixSend, String(orderId), button) : sendPending(orderId, button);
}
