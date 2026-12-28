/** 저장을 기기에 넣고 지우기. */

import { currentSubject } from './device-db';
import { dropKey, inStore } from './device-store';
import { page, type NewWrite } from './device-types';

/** 기기에 넣을 수 있는 보통 객체로 바꾼다. 위조 요청을 막는 표시는 보낼 때 새로 붙으므로 뺀다. */
export function plainHeaders(headers?: HeadersInit): Record<string, string> {
  const plain: Record<string, string> = {};
  new Headers(headers || {}).forEach((value, name) => {
    if (name !== 'x-csrf-token') plain[name] = value;
  });
  return plain;
}

/** 남은 수가 바뀌었다고 알린다. */
export function notify(failed: boolean): void {
  window.dispatchEvent(new CustomEvent('foms:sync-changed', { detail: { source: 'flush', failed } }));
}

/** 기기에 넣고, 다 적힌 뒤 그 번호를 준다. */
export async function queueWrite(entry: NewWrite): Promise<number> {
  const item = { createdAt: Date.now(), subject: currentSubject(), ...entry, headers: plainHeaders(entry?.headers) };
  const id = await inStore('readwrite', (store) => {
    const added = store.add(item) as IDBRequest<number>;
    const { key } = item;
    if (key) added.onsuccess = () => dropKey(store, key, added.result - 1, item.since);
    return added;
  });
  page.fomsOfflineStore?.onAdded?.();
  return id;
}

export function isOfflineEnabled(): boolean {
  return page.FOMS_OFFLINE_SW_ENABLED === true || !!document.querySelector("[data-offline-sw='true']");
}

export async function enqueueRequest(url: string, options?: Partial<NewWrite>): Promise<number> {
  if (!isOfflineEnabled()) throw new Error('offline queue disabled');
  return queueWrite({
    url,
    method: options?.method || 'GET',
    headers: options?.headers || {},
    body: options?.body || null,
    key: options?.key || null,
    earlier: options?.earlier || [],
    since: options?.since || 0,
  });
}

/** key 로 넣어 둔 것을 지운다. `upto` 와 `since` 의 뜻은 `dropKey` 와 같다. */
export async function forget(key: string, upto?: number, since?: number): Promise<void> {
  try {
    await inStore('readwrite', (store) => dropKey(store, key, upto, since));
    notify(false);
  } catch (error) {
    console.warn('[foms-sync] forget failed', error);
  }
}
