/**
 * 도면 장의 공장(1공장 · 2공장)을 옮기는 저장과 확인 창. 마법사와 작업실이 함께 쓴다.
 *
 * 누가 언제 옮길 수 있는지는 서버가 정한다. 여기서는 묻고, 보내고, 서버가 준 까닭을 그대로 보여 준다.
 */
import { reasonText } from '../../shell/api';
import { sendJson } from '../customer/dom';

type Act = () => void;

/** 서버가 돌려준 것. 옮긴 뒤의 공장 표와 판 번호이거나, 옮기지 못한 까닭의 부호다. */
type Details = Record<string, unknown> & { code?: string };

interface Moved {
  ok: true;
  data: Details;
}

interface Refused {
  ok: false;
  code: string;
  message: string;
  data: Details;
}

/** 옮길 장 하나. 마법사 시트면 `sheet_id`, 올린 파일이면 `key` 로 가리킨다. */
interface Item {
  sheet_id?: string;
  key?: string;
  factory: number;
}

/** 창마다 적는 것. `anchor` 는 누른 자리다. */
interface About {
  to: number;
  sub?: string;
  anchor?: Element | null;
}

interface Closing {
  onClose?: Act;
}

interface MoveOptions extends About {
  orderId: string | number;
  item: Item;
  /** 보내기 직전에 true, 답을 받으면 false 로 부른다. */
  before?: (isWaiting: boolean) => void;
  after?: (result: Moved) => void;
  /** true 를 돌려주면 막힘 창을 띄우지 않는다. */
  onBlocked?: (result: Refused) => boolean;
}

interface Choice {
  text: string;
  go?: boolean;
}

interface DialogOptions extends Closing {
  title: string;
  sub?: string;
  body: string;
  alert?: boolean;
  buttons: Choice[];
  anchor?: Element | null;
  onGo?: Act;
}

const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';

export function label(factory: unknown): string {
  return Number(factory) === 2 ? '2공장' : '1공장';
}

function newKey(): string {
  return `sf-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/** 공장을 저장한다. 하나라도 막히면 서버가 아무것도 바꾸지 않는다. 생산에 내려간 장이면 `isConfirmed` 가 참이어야 저장된다. */
export async function post(orderId: string | number, items: Item[], isConfirmed?: boolean): Promise<Moved | Refused> {
  const url = `/api/orders/${encodeURIComponent(orderId)}/drawing/sheet-factory`;
  const body = { items, idempotency_key: newKey(), confirmed: Boolean(isConfirmed) };
  try {
    const { data } = await sendJson<{ data?: Details; error?: string }>(url, body);
    const details = data?.data || {};
    if (data?.success) return { ok: true, data: details };
    return { ok: false, code: details.code || 'SAVE_FAILED', message: reasonText(data?.error) || FAIL, data: details };
  } catch (error) {
    console.warn('[sheet-factory] post', error);
    return { ok: false, code: 'NETWORK', message: FAIL, data: {} };
  }
}

/** 열린 부트스트랩 창에서 불렀으면 그 창 안에 둔다. 밖에 두면 그 창이 새 창 단추의 초점을 빼앗는다. */
function hostFor(anchor: Element | null | undefined): Element {
  return anchor?.closest('.modal.show') ?? document.body;
}

function el<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, className: string, text?: string): HTMLElementTagNameMap[Tag] {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/** 창 속을 채우고 단추를 돌려준다. */
function fillDialog(dialog: HTMLDialogElement, options: DialogOptions): HTMLButtonElement[] {
  const box = el('div', 'dsf-dialog__box');
  const title = el('h2', 'dsf-dialog__title', options.title);
  title.id = `dsf-t-${Math.random().toString(36).slice(2, 8)}`;
  dialog.setAttribute('aria-labelledby', title.id);
  if (options.alert) dialog.setAttribute('role', 'alertdialog');
  box.append(title);
  if (options.sub) box.append(el('p', 'dsf-dialog__sub', options.sub));
  const body = el('p', `dsf-dialog__body${options.alert ? ' is-block' : ''}`, options.body);
  if (options.alert) body.setAttribute('role', 'alert');
  const foot = el('div', 'dsf-dialog__foot');
  const buttons = options.buttons.map(({ text, go }) => {
    const button = el('button', `dsf-dialog__btn${go ? ' is-go' : ''}`, text);
    button.type = 'button';
    return button;
  });
  foot.append(...buttons);
  box.append(body, foot);
  dialog.append(box);
  return buttons;
}

/** 창을 띄운다. 처음 초점은 아무것도 바꾸지 않는 첫 단추에 둔다. */
function open(options: DialogOptions): HTMLDialogElement {
  const back = document.activeElement as HTMLElement | null;
  const dialog = el('dialog', 'dsf-dialog');
  const buttons = fillDialog(dialog, options);
  let isGoing = false;
  buttons.forEach((button, index) => button.addEventListener('click', () => {
    isGoing = Boolean(options.buttons[index]?.go);
    dialog.close();
  }));
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });
  // Esc 가 새 나가면 뒤에 열린 전달 창까지 함께 닫힌다.
  dialog.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') event.stopPropagation();
  });
  dialog.addEventListener('close', () => {
    dialog.remove();
    if (back && document.contains(back)) back.focus?.();
    if (isGoing) options.onGo?.();
    options.onClose?.();
  });
  hostFor(options.anchor).append(dialog);
  dialog.showModal();
  buttons[0]?.focus();
  return dialog;
}

/** 생산에 이미 내려간 장을 옮기기 전에 묻는다. */
export function confirmMove({ to, sub, anchor, onGo, onClose }: About & Closing & { onGo?: Act }): HTMLDialogElement {
  const factory = label(to);
  return open({
    title: `${factory}으로 옮길까요?`,
    sub,
    body: "생산에 이미 내려간 도면이에요. 옮기면 1공장 · 2공장 화면에 '바뀜'으로 알려요.",
    buttons: [{ text: '그대로' }, { text: `${factory}으로 옮기기`, go: true }],
    onGo,
    onClose,
    anchor,
  });
}

/** 옮길 수 없는 까닭을 보인다. 서버 글의 앞머리가 제목과 같으면 그 뒤만 적는다. */
export function showBlocked({ to, message, sub, anchor, onClose }: About & Closing & { message?: string }): HTMLDialogElement {
  const title = `${label(to)}으로 옮길 수 없어요`;
  const text = String(message || FAIL);
  const head = `${title} — `;
  return open({
    title,
    sub,
    body: text.startsWith(head) ? text.slice(head.length) : text,
    alert: true,
    buttons: [{ text: '닫기' }],
    onClose,
    anchor,
  });
}

/** 장 하나를 옮긴다. 서버가 물어 오면 확인 창을 띄우고, 막히면 까닭을 보인다. */
export function move(options: MoveOptions): Promise<void> {
  const { orderId, item, to, sub, anchor } = options;
  async function send(isConfirmed: boolean): Promise<void> {
    options.before?.(true);
    const result = await post(orderId, [item], isConfirmed);
    options.before?.(false);
    if (result.ok) {
      options.after?.(result);
      return;
    }
    if (!isConfirmed && result.code === 'CONFIRM_REQUIRED') {
      confirmMove({ to, sub, anchor, onGo: () => { void send(true); } });
      return;
    }
    if (options.onBlocked?.(result)) return;
    showBlocked({ to, message: result.message, sub, anchor });
  }
  return send(false);
}
