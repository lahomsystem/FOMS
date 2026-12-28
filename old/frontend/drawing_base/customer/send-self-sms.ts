/**
 * 고객에게 보내기의 [내 폰 문자]를 PC 에서 보여 준다.
 *
 * 휴대폰에서는 보내기 창이 문자 앱을 바로 연다. PC 에는 문자 앱이 없는 경우가 많아, 같은 문자를 창 안에 보여 주고 [문자 내용 복사]와 [문자 앱 열기]를 준다.
 * 'foms:self-sms' 를 받아 preventDefault 하면 보내기 창은 문자 앱을 열지 않는다.
 */
import { attr, q, show, startOnce, targetOf } from './dom';

/** `modal` 은 문자를 만든 창이다. */
export interface SelfSms {
  modal: Element;
  href: string;
  to: string;
  text: string;
}

const MODAL_ID = 'dwCustomerSendModal';
const WIDE = '(min-width: 992px)';

function onSelfSms(event: Event): void {
  const { modal, href, to, text } = (event as CustomEvent<SelfSms>).detail;
  const box = q(modal, '[data-self-sms-box]');
  if (!box || !window.matchMedia?.(WIDE).matches) return;
  event.preventDefault();
  const receiver = q(modal, '[data-self-sms-to]');
  const message = q<HTMLTextAreaElement>(modal, '#dw-self-sms-text');
  if (receiver) receiver.textContent = to;
  if (message) message.value = text;
  q(modal, '[data-self-sms-open]')?.setAttribute('href', href || '#');
  show(q(modal, '[data-send-status]'), '링크를 만들었어요. 아래 문자를 휴대폰으로 보내 주세요(보냈는지는 기록되지 않아요).');
  box.classList.remove('d-none');
}

/** 복사한 결과를 단추에 2초 동안 적는다. */
function copied(button: Element, ok: boolean): void {
  const original = attr(button, 'data-label') || (button.textContent ?? '');
  button.setAttribute('data-label', original);
  button.textContent = ok ? '복사했어요' : '복사하지 못했어요 — 글을 직접 골라 복사해 주세요';
  window.setTimeout(() => { button.textContent = original; }, 2000);
}

async function copy(button: Element, message: HTMLTextAreaElement): Promise<void> {
  try {
    await navigator.clipboard.writeText(message.value);
    copied(button, true);
  } catch {
    message.select();
    copied(button, false);
  }
}

function onClick(event: Event): void {
  const button = targetOf(event)?.closest('[data-self-sms-copy]');
  const message = q<HTMLTextAreaElement>(document, '#dw-self-sms-text');
  if (button && message) void copy(button, message);
}

/** 창을 다시 열면 지난 문자 칸은 접는다. */
function onOpen(event: Event): void {
  const root = targetOf(event);
  if (root?.id === MODAL_ID) q(root, '[data-self-sms-box]')?.classList.add('d-none');
}

export function startSelfSms(): void {
  startOnce('__FOMS_DRAWING_CUSTOMER_SELF_SMS_BOUND', () => {
    document.addEventListener('foms:self-sms', onSelfSms);
    document.addEventListener('click', onClick);
    document.addEventListener('show.bs.modal', onOpen);
  });
}
