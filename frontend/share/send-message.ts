/** 문자 · 알림톡 보내기. */
import { ensureSaved } from './send-create';
import { type Created, KIND_LABELS, type Reply, buttonOf, currentOrderId, errorLabel, flash, postJson, sending, setNotice } from './send-parts';

interface SendResult {
  sent?: boolean;
  error?: string | null;
  last_share?: object | null;
}

type Channel = 'sms' | 'alimtalk';

const CHANNEL_NAMES: Readonly<Record<Channel, string>> = { sms: '문자', alimtalk: '알림톡' };

const alertStaff = (text: string): void => window.alert(text);

/** 방금 보낸 기록을 화면의 발송 표시에 알린다. 서버가 기록을 주지 않으면 표시를 그대로 둔다. */
function publishTrace(record: object | null | undefined): void {
  if (record) document.dispatchEvent(new CustomEvent('foms:share-trace-update', { detail: { record } }));
}

/** 보냈으면 null, 못 보냈으면 까닭을 돌려준다. */
function refusedBy(reply: Reply<SendResult> | null): string | null {
  publishTrace(reply?.data?.last_share);
  if (reply?.success && reply.data?.sent) return null;
  return reply?.error || reply?.data?.error || 'network';
}

function sendLink(channel: Channel, shareId: number, token: string): Promise<Reply<SendResult> | null> {
  return postJson(`/api/share/send-${channel}/${shareId}`, { token });
}

/** 창에서 방금 만든 링크를 보낸다. 열쇠 원문은 만든 직후에만 있어서 창을 닫으면 보낼 수 없다. */
export async function sendIssued(channel: Channel): Promise<void> {
  const name = CHANNEL_NAMES[channel];
  const { issued } = sending;
  if (!issued?.token) {
    setNotice(`먼저 링크를 발급하세요 — ${name}${channel === 'sms' ? '는' : '은'} 발급 직후에만 보낼 수 있습니다.`);
    return;
  }
  const button = buttonOf(`erp-share-${channel}-btn`);
  if (button?.disabled) return;
  if (button) button.disabled = true;
  try {
    const refused = refusedBy(await sendLink(channel, issued.shareId, issued.token));
    setNotice(refused ? `${name} 발송 실패 — ${errorLabel(refused)}` : '');
    if (!refused) flash(button, '발송됨');
  } catch {
    setNotice(`${name} 발송 실패 — ${errorLabel('network')}`);
  } finally {
    if (button) button.disabled = false;
  }
}

/** 아이폰과 맥은 본문 앞에 `&` 를, 나머지는 `?` 를 붙여야 본문이 채워진다. */
function smsAddress(phone: string, text: string): string {
  const mark = /iPad|iPhone|iPod|Macintosh/.test(navigator.userAgent) ? '&' : '?';
  return `sms:${phone}${mark}body=${encodeURIComponent(text)}`;
}

async function openSmsApp(orderId: number, kind: string): Promise<void> {
  try {
    const reply = await postJson<Created>(`/api/share/create/${orderId}`, { kind });
    if (!reply?.success || !reply.data) {
      alertStaff(`발급 실패 — ${errorLabel(reply?.error)}`);
      return;
    }
    const { to_phone: phone, sms_text: text, url } = reply.data;
    if (phone) window.location.href = smsAddress(phone, text || url);
    else alertStaff(errorLabel('no_valid_phone'));
  } catch {
    alertStaff(`발급 실패 — ${errorLabel('network')}`);
  }
}

/** 직원 휴대폰의 문자 앱을 연다. 보내는 것은 직원이 하므로 서버에는 링크를 만든 기록만 남는다. */
export async function sendByOwnPhone(kind: string): Promise<void> {
  if (sending.busy) return;
  sending.busy = true;
  try {
    if (!(await ensureSaved(alertStaff))) return;
    const orderId = currentOrderId();
    if (orderId) await openSmsApp(orderId, kind);
    else alertStaff('저장 후 공유할 수 있습니다.');
  } finally {
    sending.busy = false;
  }
}

async function createAndSend(kind: string): Promise<string | null> {
  const made = await postJson<Created>(`/api/share/create/${currentOrderId()}`, { kind });
  if (!made?.success || !made.data) return made?.error || 'network';
  return refusedBy(await sendLink('alimtalk', made.data.share_id, made.data.token));
}

/** 창을 열지 않고 링크를 만들어 바로 알림톡을 보낸다. */
export async function sendQuickAlimtalk(button: HTMLButtonElement): Promise<void> {
  if (sending.busy || button.disabled) return;
  const kind = button.getAttribute('data-share-kind') || 'drawing';
  if (!window.confirm(`고객에게 ${KIND_LABELS[kind] ?? '문서'} 알림톡을 보낼까요?\n`
    + '고객이 [문서 받기]를 누르면 카톡 상담으로 링크가 갑니다(카톡을 못 받으면 문자로).')) return;
  sending.busy = true;
  button.disabled = true;
  try {
    if (!(await ensureSaved(alertStaff))) return;
    const refused = await createAndSend(kind);
    if (refused) alertStaff(`알림톡 발송 실패 — ${errorLabel(refused)}`);
    else flash(button, '발송됨');
  } catch (error) {
    alertStaff(`알림톡 발송 실패 — ${errorLabel(error instanceof Error && error.message ? error.message : 'network')}`);
  } finally {
    sending.busy = false;
    button.disabled = false;
  }
}
