/**
 * 도면 수정 요청과 당일 실측 긴급 추가를 알리는 창.
 * `interrupt` 가 켜진 알림은 확인을 눌러야 닫히는 가운데 창으로, `notice` 가 켜진 알림은 쪽지로 띄운다. 어느 쪽인지는 서버가 정한다.
 * 쓰는 쪽: `window.FOMSDrawingAlert.show / notice / handle / bindSocket / dismiss / markShown`
 * 알리는 이벤트: document `foms:alert-shown` · `foms:alert-ack` (`detail.id`). 탭끼리 맞추는 스크립트가 듣는다.
 */

import { ask, offer } from '../../shell/hub';
import { type AlertData, keyOf, MEASURE_KIND } from './drawing-alert-data';
import { addNotice } from './drawing-alert-notice';
import { postState } from './drawing-alert-post';
import { beep, watchPrime } from './drawing-alert-sound';
import { ensureRoot, fill, ROOT_ID } from './drawing-alert-view';

type AlertSocket = { on?: (name: string, listener: (data: AlertData) => void) => void; __fomsDrawingAlertBound?: boolean };

const shown: Record<string, boolean> = Object.create(null);
let queue: { key: string; data: AlertData }[] = [];
let currentKey: string | null = null;

const emit = (name: string, id: string): void => { document.dispatchEvent(new CustomEvent(name, { detail: { id } })); };

function render(data: AlertData, key: string): void {
  const root = ensureRoot(acknowledge);
  currentKey = key;
  root.dataset.notificationId = key;
  fill(root, data);
  root.hidden = false;
  document.documentElement.classList.add('foms-drawing-alert-open');
  root.querySelector<HTMLElement>('[data-role="ack"]')?.focus();
  beep(data.alert_kind);
  if (data.alert_kind === MEASURE_KIND) emit('foms:alert-shown', key);
}

function showNext(): void {
  const next = queue.shift();
  if (next) render(next.data, next.key);
}

function hideRoot(root: HTMLElement): void {
  root.hidden = true;
  root.dataset.notificationId = '';
  currentKey = null;
  document.documentElement.classList.remove('foms-drawing-alert-open');
}

function acknowledge(root: HTMLElement, close: boolean): void {
  const notifId = root.dataset.notificationId;
  // 다른 탭의 창까지 닫는 것은 당일 실측뿐이다.
  if (notifId && root.dataset.kind === MEASURE_KIND) emit('foms:alert-ack', notifId);
  if (close) {
    hideRoot(root);
    showNext();
  }
  if (!notifId) return;
  postState(notifId, 'ack', 'drawing-alert-ack');
  postState(notifId, 'read', 'drawing-alert-ack');
}

/** 같은 알림은 한 번만 띄운다. 이미 띄운 것이면 null 이다. */
function claim(data: AlertData): string | null {
  const key = keyOf(data);
  if (key && shown[key]) return null;
  if (key) shown[key] = true;
  return key;
}

function show(data?: AlertData | null): boolean {
  if (!data || data.interrupt !== true) return false;
  const key = claim(data);
  if (key === null) return false;
  const root = document.getElementById(ROOT_ID);
  // 당일 실측이 끼면 줄을 세운다. 덮어쓰면 앞 알림이 확인되지 않는다. 도면끼리는 덮어쓴다.
  if (root && !root.hidden && (data.alert_kind === MEASURE_KIND || root.dataset.kind === MEASURE_KIND)) queue.push({ key, data });
  else render(data, key);
  return true;
}

/** 다른 탭에서 확인한 알림을 닫는다. 확인은 다시 보내지 않는다. */
function dismiss(notificationId?: string | number | null): boolean {
  const key = String(notificationId == null ? '' : notificationId);
  if (!key) return false;
  shown[key] = true;
  const root = document.getElementById(ROOT_ID);
  if (root && !root.hidden && currentKey === key) {
    hideRoot(root);
    showNext();
  } else {
    queue = queue.filter((item) => item.key !== key);
  }
  return true;
}

function markShown(id?: string | number | null): void {
  if (id != null && id !== '') shown[String(id)] = true;
}

function notice(data?: AlertData | null): boolean {
  if (!data || data.notice !== true) return false;
  const key = claim(data);
  if (key === null) return false;
  addNotice(data, key);
  return true;
}

function handle(data?: AlertData | null): boolean {
  if (!data) return false;
  if (data.interrupt === true) return show(data);
  if (data.notice === true) return notice(data);
  return false;
}

function bindSocket(socket?: AlertSocket | null): boolean {
  if (!socket || typeof socket.on !== 'function') return false;
  if (socket.__fomsDrawingAlertBound) return true;
  socket.__fomsDrawingAlertBound = true;
  socket.on('erp_notification', (data) => { handle(data); });
  return true;
}

if (!ask('FOMSDrawingAlert')) {
  watchPrime();
  offer('FOMSDrawingAlert', { show, notice, handle, bindSocket, dismiss, markShown }, { forOldScripts: true });
}
