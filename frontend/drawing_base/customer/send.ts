/**
 * '고객에게 보내기' 창. 공유 링크를 만들어 알림톡 · 회사 문자 · 내 문자 앱으로 보낸다.
 *
 * 누를 때마다 새 링크가 생기므로 답이 올 때까지 단추를 잠근다. 보내기 전에 막힌 것이 분명하면 방금 만든 링크를 거둔다.
 * 나갔는지 알 수 없으면 링크를 거두지 않고 단추도 잠근 채 둔다. 고객에게 두 번 가지 않게 하려는 것이다.
 */
import { reasonText } from '../../shell/api';
import { offer } from '../../shell/hub';
import { type Refusal, attr, openerOf, postJson, q, show, startOnce, targetOf } from './dom';
import { savePhone } from './save-phone';
import type { SelfSms } from './send-self-sms';
import { type OtherPhone, channelOf, failed, kindOf, lockButtons, otherPhone, refresh, resetSheet, stateOf, unsure } from './send-sheet';
import { CHANNEL_LABELS, type Channel, type Kind, UNSURE, label, smsHref } from './send-words';
import { finished, waiting } from './signal';

interface Share {
  share_id: string | number;
  token: string;
  to_phone?: string;
  sms_text?: string;
  url: string;
}

interface Sent {
  sent?: boolean;
  error?: string;
}

const MODAL_ID = 'dwCustomerSendModal';
const PRE_SEND_FAIL = [400, 401, 403, 404, 409, 410, 503];
const READ_TOAST_MS = 1800;

const modal = (): HTMLElement | null => document.getElementById(MODAL_ID);
const tellFinished = (root: Element, message: string): boolean => finished(root, { orderId: attr(root, 'data-order-id'), dialog: 'send', message });

/** 방금 만든 링크를 거둔다. 실패해도 발급 기록에서 다시 거둘 수 있어 넘어간다. */
async function revokeShare(shareId: Share['share_id']): Promise<void> {
  if (!shareId) return;
  try {
    await fetch(`/api/share/revoke/${encodeURIComponent(shareId)}`, { method: 'POST', credentials: 'same-origin' });
  } catch { /* 위에 적은 대로 넘어간다. */ }
}

/** 적은 번호를 주문에도 저장한다. 저장하지 못했으면 그 글을 창에 남기고 거짓을 준다. */
async function finishSaved(root: Element, phone: string, doneText: string): Promise<boolean> {
  if (!phone || !q<HTMLInputElement>(root, '#dw-send-save-phone')?.checked) return true;
  const saved = await savePhone(attr(root, 'data-order-id'), phone, root);
  if (saved.ok) return true;
  show(q(root, '[data-send-status]'), `${doneText} 주문 번호 저장은 못 했어요 — ${saved.error}`);
  stateOf(root).reloadOnHide = true;
  return false;
}

/** 화면 위에 보냈다는 알림을 띄운다. 곧 화면을 새로 읽으므로 스스로 사라지지 않는다. */
function showToast(text: string): void {
  const wrap = document.createElement('div');
  const item = document.createElement('div');
  wrap.className = 'erp-pro-toast';
  wrap.setAttribute('role', 'status');
  item.className = 'erp-pro-toast__item';
  item.textContent = `✓ ${text}`;
  wrap.appendChild(item);
  document.body.appendChild(wrap);
}

/** 링크를 만든다. 만들지 못했으면 까닭을 창에 적고 null 을 준다. */
async function createShare(root: Element, kind: Kind): Promise<Share | null> {
  const { data, thrown } = await postJson<{ data?: Share }>(`/api/share/create/${encodeURIComponent(attr(root, 'data-order-id'))}`, { kind });
  if (thrown) unsure(root, '링크를 만들었는지 확실하지 않아요 — 닫으면 새로고침해 상태 줄을 확인해요');
  else if (data?.success && data.data) return data.data;
  else failed(root, `링크를 만들지 못했어요 — ${label(reasonText(data?.error) || 'network')}`);
  return null;
}

/** 문자 앱을 연다. PC 에서는 창 안에 문자를 보여 주는 쪽(send-self-sms)이 받아 문자 앱을 열지 않는다. */
async function openMySms(root: Element, share: Share, phone: string): Promise<void> {
  const to = phone || share.to_phone || '';
  if (!to) {
    await revokeShare(share.share_id);
    failed(root, label('no_valid_phone'));
    return;
  }
  const state = Object.assign(stateOf(root), { locked: true, reloadOnHide: true, closeText: '문자 앱을 열었어요.' });
  show(q(root, '[data-send-status]'), '문자 앱을 열었어요. 링크를 만들었어요(직접 보낸 경우 보냈는지는 기록되지 않아요).');
  await finishSaved(root, phone, state.closeText);
  const text = share.sms_text || share.url;
  const detail: SelfSms = { modal: root, href: smsHref(to, text), to, text };
  const isUntaken = document.dispatchEvent(new CustomEvent('foms:self-sms', { cancelable: true, detail }));
  if (isUntaken) window.location.href = detail.href;
  else state.closeText = '링크를 만들었어요.';
}

/** 보내지 못했을 때 창을 정리한다. 나갔을 수 있는 답이면 링크도 단추도 그대로 둔다. */
async function explain(root: Element, channel: Channel, shareId: Share['share_id'], status: number, answer: Refusal & { data?: Sent }): Promise<void> {
  const inner = answer.data?.error;
  if (PRE_SEND_FAIL.includes(status)) {
    await revokeShare(shareId);
    failed(root, `${CHANNEL_LABELS[channel]}을 보내지 못했어요 — ${label(reasonText(answer.error) || reasonText(inner))}`);
    return;
  }
  const code = reasonText(inner) || reasonText(answer.error);
  if (status !== 200 || ['', 'network', 'unknown'].includes(code)) {
    unsure(root, UNSURE);
    return;
  }
  // 문자 회사가 받지 않아 고객에게 가지 않았다. 실패한 기록이 남으므로 링크는 거두지 않는다.
  stateOf(root).reloadOnHide = true;
  failed(root, `${CHANNEL_LABELS[channel]}이 접수되지 않았어요 — ${label(code)}`);
}

function doneTextOf(root: Element, kind: Kind): string {
  const customer = attr(root, 'data-customer-name');
  const round = attr(root, 'data-round-label');
  const document = kind === 'estimate' ? '계약서를' : `${round ? `${round} ` : ''}도면을`;
  return `${customer ? `${customer} ` : ''}고객님께 ${document} 보냈어요.`;
}

/** 링크를 만들어 보낸다. 다 끝났으면 알림 글을, 창에 남아 글을 읽어야 하면 빈 글을 준다. */
async function send(root: Element, channel: Channel, phone: string): Promise<string> {
  const kind = kindOf(root);
  const share = await createShare(root, kind);
  if (!share) return '';
  const doneText = doneTextOf(root, kind);
  if (channel === 'mine') {
    await openMySms(root, share, phone);
    return '';
  }
  const url = `/api/share/${channel === 'company' ? 'send-sms' : 'send-alimtalk'}/${encodeURIComponent(share.share_id)}`;
  const { status, data, thrown } = await postJson<{ data?: Sent }>(url, {
    token: share.token, source_screen: 'drawing_tab', ...(phone ? { to_phone: phone } : {}),
  });
  if (thrown) {
    unsure(root, UNSURE);
    return '';
  }
  if (status !== 200 || data?.data?.sent !== true) {
    await explain(root, channel, share.share_id, status, data ?? {});
    return '';
  }
  stateOf(root).locked = true;
  if (!await finishSaved(root, phone, doneText)) return '';
  show(q(root, '[data-send-status]'), doneText);
  return doneText;
}

async function sendWhileWaiting(root: Element, channel: Channel, phone: string): Promise<string> {
  waiting(root, true);
  try {
    return await send(root, channel, phone);
  } finally {
    waiting(root, false);
  }
}

async function submit(root: Element): Promise<void> {
  const state = stateOf(root);
  if (state.busy || state.locked) return;
  const channel = channelOf(root);
  const { raw, phone }: OtherPhone = otherPhone(root);
  if (raw && !phone) {
    show(q(root, '[data-send-error]'), label('invalid_phone'));
    return;
  }
  state.busy = true;
  lockButtons(root, true);
  show(q(root, '[data-send-error]'), '');
  const doneText = await sendWhileWaiting(root, channel, phone);
  if (!doneText) return;
  // 신호를 받은 화면이 바로 창을 닫아도 신호가 또 나가지 않게 잠시 꺼 둔다.
  const { reloadOnHide } = state;
  state.reloadOnHide = false;
  if (tellFinished(root, doneText)) return;
  state.reloadOnHide = reloadOnHide;
  showToast(`${CHANNEL_LABELS[channel]} 발송 완료 — ${doneText}`);
  setTimeout(() => window.location.reload(), READ_TOAST_MS);
}

function onOpen(event: Event): void {
  const root = targetOf(event);
  if (root?.id === MODAL_ID) resetSheet(root, attr(openerOf(event), 'data-customer-send-mode') === 'again');
}

function onClosed(event: Event): void {
  const root = targetOf(event);
  if (root?.id !== MODAL_ID) return;
  const state = stateOf(root);
  if (!state.reloadOnHide) return;
  state.reloadOnHide = false;
  if (!tellFinished(root, state.closeText)) window.location.reload();
}

function onEdit(event: Event): void {
  const root = modal();
  if (root?.contains(targetOf(event))) refresh(root);
}

/** 다른 번호로 보내는 칸을 펴고 접는다. */
function togglePhone(root: Element, toggle: Element): void {
  const box = q(root, '[data-send-phone-edit]');
  box?.classList.toggle('d-none');
  toggle.setAttribute('aria-expanded', String(Boolean(box && !box.classList.contains('d-none'))));
  refresh(root);
}

function onClick(event: Event): void {
  const root = modal();
  const target = targetOf(event);
  const toggle = target?.closest('[data-send-phone-toggle]');
  if (!root) return;
  if (toggle) togglePhone(root, toggle);
  else if (target?.closest('[data-send-submit]')) {
    event.preventDefault();
    void submit(root);
  }
}

export function startSend(): void {
  startOnce('__FOMS_DRAWING_CUSTOMER_SEND_BOUND', () => {
    offer('FomsCustomerSend', { savePhone }, { forOldScripts: true });
    document.addEventListener('show.bs.modal', onOpen);
    // 창을 지우는 쪽보다 먼저 받아야 신호가 문서까지 올라간다.
    document.addEventListener('hidden.bs.modal', onClosed, true);
    document.addEventListener('change', onEdit);
    document.addEventListener('input', onEdit);
    document.addEventListener('click', onClick);
  });
}
