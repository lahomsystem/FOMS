/** 긴급 호출 창을 열고 보낸다. 주문은 붙이지 않아도 된다. */
import { hideModal, showModal, toast } from '../shell/shared-scripts';
import { clearOrder, getOrder, onSearchInput, openSearch, pickOrder, setOrder } from './call_order';
import { loadTargets, renderSelected, renderTeams, state, targetLabel, togglePerson } from './call_people';
import { callWindow, find, MODAL_ID, toggle } from './call_window';

/** 창을 열며 미리 채울 것. 단추의 속성에서 그대로 읽어 오므로 없는 것은 null 이다. */
export interface CallOptions {
  orderId?: string | number | null;
  orderLabel?: string | null;
  team?: string | null;
  message?: string | null;
}

interface CallAnswer {
  success?: boolean;
  message?: string;
  error?: unknown;
  /** 관리자가 긴급 호출을 꺼 둔 사람. */
  data?: { turned_off_names?: string[] } | null;
}

type WithWriter = Window & { FOMSNotificationWrite?: { fetch?: (url: string, options: RequestInit) => Promise<Response> } };

const MAX_MESSAGE = 500;
const NOT_SENT = '긴급 호출을 보내지 못했어요.';

function showError(text: string): void {
  const el = find('[data-foms-urgent-error]');
  if (!el) return;
  el.textContent = text || '';
  toggle(el, !!text);
}

function messageText(): string {
  const el = find<HTMLTextAreaElement>('[data-foms-urgent-message]');
  return el ? String(el.value || '').trim() : '';
}

/** 보내기 단추에 다음에 할 일을 적고, 다 채웠을 때만 누를 수 있게 한다. */
function syncSend(): void {
  const btn = find<HTMLButtonElement>('[data-foms-urgent-send]');
  if (!btn) return;
  let label;
  let ready = false;
  if (!state.selected.length) label = '받을 사람을 골라 주세요';
  else if (!messageText()) label = '사유를 적어 주세요';
  else { label = targetLabel() + '에게 보내기'; ready = true; }
  if (state.sending) label = '보내는 중...';
  btn.textContent = label;
  btn.disabled = !ready || state.sending;
  btn.classList.toggle('btn-danger', ready);
  btn.classList.toggle('btn-secondary', !ready);
}

/** 지금 화면의 주문. 화면이 적어 둔 것이 없으면 대시보드에서 펼쳐 둔 주문을 쓴다. */
function contextOrder(): { id: string; label: string } | null {
  const el = document.querySelector('[data-urgent-context-order-id]');
  if (el) {
    const id = el.getAttribute('data-urgent-context-order-id');
    if (id) return { id: id, label: el.getAttribute('data-urgent-context-order-label') || '' };
  }
  const open = document.querySelector('.collapse.show[id^="order-detail-collapse-"]');
  if (open) return { id: open.id.replace('order-detail-collapse-', ''), label: '' };
  return null;
}

/** 지난번에 적은 것을 지우고 미리 채울 것을 넣는다. */
function fillWindow(opts: CallOptions): void {
  state.team = String(opts.team || '');
  state.selected = [];
  renderSelected();
  const msg = find<HTMLTextAreaElement>('[data-foms-urgent-message]');
  if (msg) msg.value = String(opts.message || '').slice(0, MAX_MESSAGE);
  showError('');
  setOrder({ id: opts.orderId, label: opts.orderLabel });
  syncSend();
}

/** 창을 연다. 못 열었거나 앞서 누른 호출을 아직 보내는 중이면 false 다. */
export function openCall(opts?: CallOptions | null): boolean {
  const r = callWindow();
  if (!r || !window.bootstrap?.Modal) {
    toast('긴급 호출 창을 열 수 없어요. 화면을 새로고침해 주세요.');
    return false;
  }
  if (state.sending) return false;
  fillWindow(opts || {});
  showModal(r);
  loadTargets();
  return true;
}

function readAnswer(res: Response): Promise<CallAnswer | null> {
  return res.json().then(function (d: CallAnswer | null) {
    if (!res.ok) throw new Error(String((d && (d.message || d.error)) || NOT_SENT));
    return d;
  });
}

/** 창을 닫고 보냈다고 알린다. 받지 못하는 사람이 있으면 이름을 함께 보인다. */
function showSent(data: CallAnswer | null, sentLabel: string): void {
  if (!data || !data.success) throw new Error((data && data.message) || NOT_SENT);
  const r = callWindow();
  if (r) hideModal(r);
  const off = (data.data && data.data.turned_off_names) || [];
  const offText = off.length ? ' ' + off.map(function (n) { return n + '님'; }).join(', ') + '은 긴급 호출을 꺼 두었습니다.' : '';
  toast((data.message || (sentLabel + '에게 보냈어요.')) + offText);
}

/** 보내는 동안 단추를 잠가 두 번 보내지 않게 한다. */
function setSending(sending: boolean): void {
  state.sending = sending;
  renderSelected();
  syncSend();
}

function sendCall(): void {
  const btn = find<HTMLButtonElement>('[data-foms-urgent-send]');
  if (!btn || btn.disabled || !state.selected.length || state.sending) return;
  const message = messageText().slice(0, MAX_MESSAGE);
  if (!message) return;
  const writer = (window as WithWriter).FOMSNotificationWrite;
  if (!writer || typeof writer.fetch !== 'function') {
    showError('긴급 호출을 보낼 수 없어요. 화면을 새로고침해 주세요.');
    return;
  }
  const body: Record<string, unknown> = { target_user_ids: state.selected.map(function (u) { return u.id; }), message: message };
  const sentLabel = targetLabel();
  const order = getOrder();
  if (order) body.order_id = Number(order.id);
  setSending(true);
  showError('');
  writer.fetch('/erp/api/urgent-call', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  })
    .then(readAnswer)
    .then(function (data) { showSent(data, sentLabel); })
    .catch(function (err: Error | null) { showError((err && err.message) || NOT_SENT); })
    .then(function () { setSending(false); });
}

export function onInput(e: Event): void {
  const t = e.target as HTMLInputElement | null;
  if (!t || !t.closest || !t.closest('#' + MODAL_ID)) return;
  if (t.hasAttribute('data-foms-urgent-message')) { syncSend(); return; }
  if (t.hasAttribute('data-foms-urgent-order-q')) onSearchInput(t);
}

/** 창을 여는 단추. 어느 화면에나 있고, 조각으로 나중에 들어오기도 한다. */
const OPENERS: Array<[selector: string, open: (button: Element) => void]> = [
  ['[data-foms-urgent-open]', () => {
    const order = contextOrder();
    openCall(order ? { orderId: order.id, orderLabel: order.label } : {});
  }],
  ['[data-foms-urgent-call]', (button) => {
    openCall({
      orderId: button.getAttribute('data-order-id'),
      orderLabel: button.getAttribute('data-urgent-order-label'),
      team: button.getAttribute('data-urgent-team'),
      message: button.getAttribute('data-urgent-message'),
    });
  }],
];

/** 창 안의 단추. */
const BUTTONS: typeof OPENERS = [
  ['[data-foms-urgent-team]', (button) => { state.team = button.getAttribute('data-foms-urgent-team')!; renderTeams(); }],
  ['[data-foms-urgent-remove], [data-foms-urgent-target]', (button) => { if (togglePerson(button)) syncSend(); }],
  ['[data-foms-urgent-order-add]', openSearch],
  ['[data-foms-urgent-order-clear]', clearOrder],
  ['[data-foms-urgent-order-hit]', pickOrder],
  ['[data-foms-urgent-send]', sendCall],
];

/** 누른 단추를 찾아 그 일을 한다. 위에 적은 것부터 보고, 하나를 찾으면 멈춘다. */
function pressFirst(buttons: typeof OPENERS, t: Element, e: Event): boolean {
  return buttons.some(([selector, act]) => {
    const button = t.closest(selector);
    if (!button) return false;
    e.preventDefault();
    act(button);
    return true;
  });
}

export function onClick(e: Event): void {
  const t = e.target as Element | null;
  if (!t || !t.closest || pressFirst(OPENERS, t, e)) return;
  if (callWindow()?.contains(t)) pressFirst(BUTTONS, t, e);
}
