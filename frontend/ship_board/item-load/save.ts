/** 상차지를 저장한다. 저장하는 동안 누른 것은 모아 두었다가 이어 보낸다. */
import { announceMovedRefs } from '../item-workers/refs-event';
import { raiseVersion, saveInLine } from '../lib/save-line';
import type { Loads } from './buttons';
import { ALL_BUTTON, BOTH_BUTTON, PICK, all, ofOrder } from './buttons';
import type { SavedLoad } from './repaint';
import { repaint } from './repaint';
import { recount } from './summary';

interface Reply {
  status: number;
  data: { success?: boolean; message?: string; data?: SavedLoad };
}

/** 저장하고 있는 주문. 처음 실린 묶음이 계속 일하므로(`main.ts`) 화면을 옮겨 다녀도 남는다. */
const busy = new Set<string>();
/** 저장하는 동안 누른 것. 주문마다 한데 모은다. */
const later = new Map<string, { from: Element; changes: Loads }>();

export const isSaving = (orderId: string): boolean => busy.has(orderId);

function newKey(): string {
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `load-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/** 알림을 띄우는 공용 스크립트가 없는 화면에서는 기록만 남긴다. */
export function toast(text: string): void {
  if (typeof window.fomsShowToast === 'function') window.fomsShowToast(text);
  else console.warn('[ship-item-load]', text);
}

/** 단추를 감싼 칸에 글 자리가 있으면 거기에, 없으면 알림으로 띄운다. */
function say(button: Element, text: string): void {
  const slot = button.closest('[data-load-mode]')?.querySelector<HTMLElement>('[data-load-msg]');
  if (slot) {
    slot.textContent = text;
    slot.hidden = !text;
  } else if (text) toast(text);
}

function versionOf(button: Element, orderId: string): number | null {
  const holder = button.closest('[data-version]') ?? document.querySelector(ofOrder(orderId, '[data-version]'));
  const version = holder?.getAttribute('data-version');
  return version ? Number(version) : null;
}

async function request(orderId: string, body: object): Promise<Reply> {
  const response = await fetch(`/api/erp/shipment/update/${encodeURIComponent(orderId)}`, {
    method: 'POST',
    credentials: 'same-origin',
    body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey() },
  });
  const data = await response.json().catch(() => null) as Reply['data'] | null;
  return { status: response.status, data: data || {} };
}

/** 저장하지 못한 까닭. 저장했으면 빈 글이다. */
function refusal({ status, data }: Reply): string {
  if (status === 409) return '다른 사람이 먼저 바꿨어요. 새로 고친 뒤 다시 골라 주세요.';
  if (status === 403) return '상차지를 바꿀 권한이 없어요.';
  return data.success ? '' : `저장하지 못했어요. ${data.message || '잠시 뒤 다시 해 주세요.'}`;
}

/** 판 번호는 앞 저장이 끝난 뒤에 읽는다. */
async function saveOnce(orderId: string, from: Element, changes: Loads): Promise<SavedLoad | null> {
  try {
    const version = versionOf(from, orderId);
    const body = { item_load: changes, ...(version !== null && { settings_version: version }) };
    const reply = await request(orderId, body);
    const why = refusal(reply);
    if (why) {
      say(from, why);
      return null;
    }
    const saved = reply.data.data ?? {};
    repaint(orderId, saved);
    raiseVersion(orderId);
    announceMovedRefs(orderId, saved.item_refs ?? {});
    recount();
    return saved;
  } catch (error) {
    console.error('[ship-item-load] 저장 실패:', error);
    say(from, '연결이 끊겨 저장하지 못했어요. 연결을 확인하고 다시 눌러 주세요.');
    return null;
  }
}

/** 저장하고 서버가 돌려준 값을 준다. 저장하지 못했거나 앞 저장이 끝나기를 기다리게 했으면 `null` 이다. */
export async function post(orderId: string, from: Element, changes: Loads): Promise<SavedLoad | null> {
  if (busy.has(orderId)) {
    later.set(orderId, { from, changes: { ...later.get(orderId)?.changes, ...changes } });
    return null;
  }
  busy.add(orderId);
  for (const button of all(ofOrder(orderId, PICK, BOTH_BUTTON, ALL_BUTTON))) button.classList.add('is-busy');
  say(from, '');
  const saved = await saveInLine(orderId, () => saveOnce(orderId, from, changes));
  busy.delete(orderId);
  for (const button of all(ofOrder(orderId, '.is-busy'))) button.classList.remove('is-busy');
  const waiting = later.get(orderId);
  later.delete(orderId);
  if (waiting && saved) void post(orderId, waiting.from, waiting.changes);
  return saved;
}
