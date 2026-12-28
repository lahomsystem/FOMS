/** 급한 알림 창의 모양을 만들고 알림 한 건을 적는다. */
import type { TrapButtons } from './urgent_keytrap';
import type { UrgentSound } from './urgent_sound';

export interface UrgentItem {
  notification_id?: number | string | null;
  notification_type?: string | null;
  title?: string | null;
  message?: string | null;
  created_by_name?: string | null;
  order_id?: number | string | null;
  orderId?: number | string | null;
  urgent?: boolean;
}

interface Refs extends TrapButtons { count: HTMLElement; title: HTMLElement; message: HTMLElement; sender: HTMLElement; error: HTMLElement }

export interface UrgentWindow { overlay: HTMLElement; refs: Refs }

/** 다른 스크립트도 이 이름으로 소리를 낸다. 먼저 걸린 것이 있으면 그것을 쓴다. */
export const sharedSound = (): UrgentSound | undefined => (window as Window & { FOMSUrgentSound?: UrgentSound }).FOMSUrgentSound;

export function idOf(item: UrgentItem | null | undefined): string {
  return String(item?.notification_id ?? '');
}

function add<K extends keyof HTMLElementTagNameMap>(parent: HTMLElement, tag: K, name: string, attributes: Record<string, string> = {}): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = name;
  Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
  parent.appendChild(node);
  return node;
}

function addButton(parent: HTMLElement, name: string, text: string, onPress: () => void): HTMLButtonElement {
  const button = add(parent, 'button', name, { type: 'button' });
  button.textContent = text;
  button.addEventListener('click', onPress);
  return button;
}

function buildRoot(): HTMLElement {
  const root = document.createElement('div');
  root.className = 'foms-urgent-alert';
  root.id = 'foms-urgent-alert';
  root.setAttribute('role', 'alertdialog');
  root.setAttribute('aria-modal', 'true');
  root.setAttribute('aria-labelledby', 'foms-urgent-alert-title');
  root.setAttribute('aria-describedby', 'foms-urgent-alert-message');
  // 바깥을 눌러도 닫히지 않고, 누름이 뒤 화면으로 새지도 않는다.
  root.addEventListener('click', (event) => event.stopPropagation());
  return root;
}

export function buildWindow(onConfirm: () => void, onOpen: () => void): UrgentWindow {
  const overlay = buildRoot();
  const box = add(overlay, 'div', 'foms-urgent-alert__box');
  const icon = add(box, 'div', 'foms-urgent-alert__icon', { 'aria-hidden': 'true' });
  add(icon, 'span', 'foms-urgent-alert__beacon');
  const count = add(box, 'div', 'foms-urgent-alert__count');
  const title = add(box, 'h1', 'foms-urgent-alert__title', { id: 'foms-urgent-alert-title' });
  const message = add(box, 'p', 'foms-urgent-alert__message', { id: 'foms-urgent-alert-message' });
  const sender = add(box, 'p', 'foms-urgent-alert__sender');
  const error = add(box, 'p', 'foms-urgent-alert__error', { role: 'status' });
  const btn = addButton(box, 'foms-urgent-alert__btn', '확인', onConfirm);
  const open = addButton(box, 'foms-urgent-alert__btn foms-urgent-alert__open', '주문 열기', onOpen);
  open.hidden = true;
  const sound = addButton(box, 'foms-urgent-alert__sound', '사이렌 소리 켜기·시험', () => sharedSound()?.test());
  add(box, 'p', 'foms-urgent-alert__sound-status', { 'data-foms-urgent-sound-status': '', role: 'status' });
  return { overlay, refs: { count, title, message, sender, error, btn, open, sound } };
}

export function writeCount({ count }: Refs, total: number): void {
  count.textContent = total > 1 ? `긴급 ${total}건 중 1` : '';
  count.hidden = total <= 1;
}

/** 주문이 딸린 알림과 네이버 클레임만 열 곳이 있다. 생산 알람은 주문이 딸려 있어도 열지 않는다. */
function canOpen(item: UrgentItem): boolean {
  const type = String(item.notification_type || '');
  const hasTarget = item.order_id || item.orderId || type === 'NAVER_ORDER_CLAIMED';
  return !!(idOf(item) && hasTarget) && !type.startsWith('PRODUCTION_FLOOR_');
}

export function writeItem({ overlay, refs }: UrgentWindow, item: UrgentItem): void {
  overlay.setAttribute('data-ntype', String(item.notification_type || ''));
  refs.title.textContent = String(item.title || '긴급 알림');
  refs.message.textContent = String(item.message || '상세 내용은 알림 패널을 확인하세요.');
  const senderName = item.notification_type === 'DRAWING_DATE_CHANGED' ? '바꾼 사람' : '보낸 사람';
  refs.sender.textContent = item.created_by_name ? `${senderName}: ${item.created_by_name}` : '';
  refs.sender.hidden = !item.created_by_name;
  refs.error.textContent = '';
  refs.error.hidden = true;
  refs.btn.disabled = false;
  refs.open.hidden = !canOpen(item);
  refs.open.disabled = false;
}

export function writeError({ error, btn, open }: Refs, text: string): void {
  error.textContent = text;
  error.hidden = false;
  btn.disabled = false;
  open.disabled = false;
  btn.focus();
}
