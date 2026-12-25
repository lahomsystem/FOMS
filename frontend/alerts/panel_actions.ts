/** 알림 창 안에서 누른 일을 서버에 남기고 화면을 고친다. */
import { toast } from '../shell/shared-scripts';
import { closeSheet, refreshBadge } from './panel';
import { loadList } from './panel_list';

type WithWrite = Window & { FOMSNotificationWrite?: { fetch?: (url: string, options: RequestInit) => Promise<Response> } };

interface WriteAnswer {
  success?: boolean;
  message?: string;
}

const API = '/erp/api/notifications';

/** 알림을 고친다. 받아들여지지 않으면 던진다. */
async function postWrite(path: string): Promise<void> {
  const helper = (window as WithWrite).FOMSNotificationWrite;
  if (typeof helper?.fetch !== 'function') throw new Error('FOMSNotificationWrite unavailable');
  const res = await helper.fetch(`${API}/${path}`, { method: 'POST', headers: { Accept: 'application/json' } });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json() as WriteAnswer | null;
  if (!data?.success) throw new Error(data?.message || 'notification write error');
}

function markRead(row: Element | null): void {
  row?.classList.remove('is-unread');
  row?.removeAttribute('data-foms-notif-unread');
}

/** 줄을 누르면 읽음을 남긴 뒤에 옮겨 간다. 남기지 못해도 옮겨 간다. */
async function onItemNav(body: HTMLElement): Promise<void> {
  const href = body.getAttribute('data-foms-notif-href');
  const row = body.closest('[data-foms-notif-row]');
  const id = row?.getAttribute('data-foms-notif-id');
  closeSheet();
  if (id != null && row?.getAttribute('data-foms-notif-unread') === '1') {
    try {
      await postWrite(`${encodeURIComponent(id)}/read`);
      markRead(row);
      refreshBadge();
    } catch (err) {
      console.error('notification read error:', err);
    }
  }
  if (href) window.location.assign(href);
}

/** 줄 하나를 고치는 단추. 두 번 눌리지 않게 막아 두고, 실패하면 다시 누를 수 있게 푼다. */
async function pressRow(btn: HTMLButtonElement, verb: string, failText: string, done: () => void): Promise<void> {
  const id = btn.getAttribute('data-foms-notif-id');
  if (id == null || btn.disabled) return;
  btn.disabled = true;
  try {
    await postWrite(`${encodeURIComponent(id)}/${verb}`);
    done();
  } catch (err) {
    console.error(`notification ${verb} error:`, err);
    btn.disabled = false;
    toast(failText);
  }
}

function onReadItem(btn: HTMLButtonElement): Promise<void> {
  return pressRow(btn, 'read', '알림 확인에 실패했습니다.', () => {
    markRead(btn.closest('[data-foms-notif-row]'));
    btn.remove();
    refreshBadge();
  });
}

function onArchiveItem(btn: HTMLButtonElement): Promise<void> {
  return pressRow(btn, 'archive', '알림 삭제에 실패했습니다.', () => {
    btn.closest('[data-foms-notif-row]')?.remove();
    refreshBadge();
  });
}

/** 확인한 급한 알림은 맨 위에서 빠져 아래 목록으로 내려간다. */
function onAck(btn: HTMLButtonElement): Promise<void> {
  return pressRow(btn, 'ack', '긴급 알림 확인에 실패했습니다.', () => {
    refreshBadge();
    void loadList();
  });
}

async function pressAll(btn: HTMLButtonElement, verb: string, failText: string): Promise<void> {
  btn.disabled = true;
  try {
    await postWrite(verb);
    refreshBadge();
    void loadList();
  } catch (err) {
    console.error(`notification ${verb} error:`, err);
    toast(failText);
  } finally {
    btn.disabled = false;
  }
}

async function onReadAll(btn: HTMLButtonElement): Promise<void> {
  if (btn.disabled) return;
  await pressAll(btn, 'read-all', '모두 읽음 처리에 실패했습니다.');
}

async function onArchiveAll(btn: HTMLButtonElement): Promise<void> {
  if (btn.disabled || !window.confirm('모든 알림을 삭제할까요?')) return;
  await pressAll(btn, 'archive-all', '모두 삭제에 실패했습니다.');
}

const PRESSES: readonly [string, (pressed: HTMLButtonElement) => Promise<void>][] = [
  ['[data-foms-notif-ack]', onAck],
  ['[data-foms-notif-read-item]', onReadItem],
  ['[data-foms-notif-archive-item]', onArchiveItem],
  ['[data-foms-notif-read-all]', onReadAll],
  ['[data-foms-notif-archive-all]', onArchiveAll],
  ['[data-foms-notif-item]', onItemNav],
];

/** 창 안에서 누른 것을 받는다. 화면을 옮기는 셸이 먼저 받으면 읽음을 남기기 전에 옮겨 가므로 이 자리에서 끝낸다. */
export function onSheetClick(e: MouseEvent): void {
  const target = e.target as Element | null;
  if (!target?.closest) return;
  // 한 알림에 상담이 여럿일 수 있어, 상담은 새 창으로 열기만 하고 읽음으로 남기지 않는다.
  if (target.closest('[data-foms-notif-consult]')) {
    e.stopImmediatePropagation();
    return;
  }
  for (const [selector, act] of PRESSES) {
    const pressed = target.closest<HTMLButtonElement>(selector);
    if (!pressed) continue;
    e.preventDefault();
    e.stopImmediatePropagation();
    void act(pressed);
    return;
  }
}
