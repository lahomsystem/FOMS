/** '고객에게 보내기' 창에 적힌 것을 읽고, 고른 것에 맞춰 창을 고쳐 그린다. */
import { attr, q, setDisabled, show, typed } from './dom';
import { type Channel, type Kind, SUBMIT_LABELS, normalizePhone } from './send-words';

interface State {
  busy: boolean;
  /** 이미 나갔을 수 있어 다시 누르지 못하게 잠갔다. */
  locked: boolean;
  /** 창을 닫으면 화면을 새로 읽는다. */
  reloadOnHide: boolean;
  /** 창을 닫을 때 빌려 쓰는 화면에 알릴 글. */
  closeText: string;
}

/** 손님 번호 대신 적은 번호. `phone` 은 번호 모양이 맞을 때만 있다. */
export interface OtherPhone {
  raw: string;
  phone: string;
}

// 상태는 창마다 둔다. 창을 갈아 끼워도 앞 주문의 늦은 답이 새 창의 상태를 바꾸지 않는다.
const states = new WeakMap<Element, State>();

const newState = (): State => ({ busy: false, locked: false, reloadOnHide: false, closeText: '' });

export function stateOf(root: Element): State {
  const state = states.get(root) ?? newState();
  states.set(root, state);
  return state;
}

function checked(root: Element, name: string): string {
  return q<HTMLInputElement>(root, `input[name="${name}"]:checked`)?.value || '';
}

export const kindOf = (root: Element): Kind => (checked(root, 'dw-send-kind') || 'drawing') as Kind;
export const channelOf = (root: Element): Channel => (checked(root, 'dw-send-channel') || 'kakao') as Channel;

export function otherPhone(root: Element): OtherPhone {
  const box = q(root, '[data-send-phone-edit]');
  if (!box || box.classList.contains('d-none')) return { raw: '', phone: '' };
  const raw = typed(root, '#dw-send-phone');
  return { raw, phone: normalizePhone(raw) };
}

export function lockButtons(root: Element, isOn: boolean): void {
  setDisabled(q<HTMLButtonElement>(root, '[data-send-submit]'), isOn);
  root.querySelectorAll<HTMLInputElement>('input[name="dw-send-kind"], input[name="dw-send-channel"]').forEach((input) => {
    input.disabled = isOn;
  });
}

/** 고객이 무엇을 받는지 알려 주는 글. */
function previewText(root: Element, kind: Kind, channel: Channel): string {
  if (channel === 'kakao' && attr(root, 'data-consult-template') === 'true') {
    return attr(q(root, 'input[name="dw-send-kind"]:checked'), 'data-consult-preview') || '링크 없는 알림톡이 가요.';
  }
  if (kind === 'bundle' && channel === 'kakao' && attr(root, 'data-bundle-both-template') === 'true') {
    return '버튼 2개(도면 · 계약서) 알림톡으로 가요. 문서 이름은 템플릿에 고정돼 회차가 안 들어가요.';
  }
  return `문서 이름: ${attr(root, `data-doc-label-${kind}`)}`;
}

export function refresh(root: Element): void {
  const channel = channelOf(root);
  const preview = q(root, '[data-send-preview]');
  if (preview) preview.textContent = previewText(root, kindOf(root), channel);
  const lacksPhone = channel !== 'mine' && attr(root, 'data-has-phone') !== 'true' && !otherPhone(root).phone;
  show(q(root, '[data-send-nophone]'), lacksPhone ? '고객 휴대폰 번호가 없어요' : '');
  const button = q<HTMLButtonElement>(root, '[data-send-submit]');
  if (!button) return;
  button.textContent = SUBMIT_LABELS[channel];
  const state = stateOf(root);
  if (!state.locked && !state.busy) button.disabled = lacksPhone;
}

/** 창을 처음 모양으로 되돌린다. 다시 보내는 것이면 지난번에 보낸 기록을 보여 준다. */
export function resetSheet(root: Element, isAgain: boolean): void {
  Object.assign(stateOf(root), newState());
  ['#dw-send-kind-drawing', '#dw-send-channel-kakao'].forEach((selector) => {
    const input = q<HTMLInputElement>(root, selector);
    if (input) input.checked = true;
  });
  lockButtons(root, false);
  const againText = q(root, '[data-send-again-text]');
  if (againText) againText.textContent = attr(root, 'data-sent-text');
  q(root, '[data-send-again]')?.classList.toggle('d-none', !isAgain);
  show(q(root, '[data-send-error]'), '');
  show(q(root, '[data-send-status]'), '');
  refresh(root);
}

/** 보내지 못한 까닭을 적고 다시 누를 수 있게 푼다. */
export function failed(root: Element, text: string): void {
  show(q(root, '[data-send-error]'), text);
  stateOf(root).busy = false;
  lockButtons(root, false);
  refresh(root);
}

/** 이미 나갔을 수 있다. 두 번 보내지 않게 잠근 채 두고, 닫으면 화면을 새로 읽는다. */
export function unsure(root: Element, text: string): void {
  show(q(root, '[data-send-error]'), text);
  Object.assign(stateOf(root), { locked: true, reloadOnHide: true });
}
