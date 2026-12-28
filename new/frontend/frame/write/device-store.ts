/** 기기 저장소에서 읽고 · 지우고 · 표시하기. */

import { currentSubject, openDb, STORE } from './device-db';
import type { InStore, SavedWrite } from './device-types';

const STORE_WAIT_MS = 1000;

/** 초안을 적는 화면이 열려 있는 동안 열어 두는 저장소. 화면을 떠나는 순간에는 새로 열 틈이 없어 적은 글을 놓친다. */
let kept: IDBDatabase | null = null;

function closeKept(): void {
  kept?.close();
  kept = null;
}

export async function keepDbOpen(): Promise<void> {
  try {
    const db = await openDb();
    closeKept();
    kept = db;
    db.onversionchange = closeKept;
    db.onclose = () => { kept = null; };
  } catch {
    // 미리 열지 못하면 넣을 때마다 연다.
  }
}

interface Opened {
  transaction: IDBTransaction;
  /** 이 일만 하려고 연 저장소. 끝나면 닫는다. */
  toClose: IDBDatabase | null;
}

/** 열어 둔 저장소가 있으면 그것을 쓰고, 없거나 끊겼으면 새로 연다. */
async function begin(mode: IDBTransactionMode): Promise<Opened> {
  if (kept) {
    try {
      return { transaction: kept.transaction(STORE, mode), toClose: null };
    } catch {
      closeKept();
    }
  }
  const db = await openDb();
  return { transaction: db.transaction(STORE, mode), toClose: db };
}

/** 다 적힌 뒤에 `work` 가 돌려준 요청의 결과를 준다. */
export const inStore: InStore = async (mode, work) => {
  const { transaction, toClose } = await begin(mode);
  try {
    return await new Promise((resolve, reject) => {
      const request = work(transaction.objectStore(STORE));
      transaction.oncomplete = () => resolve(request?.result as never);
      transaction.onerror = transaction.onabort = () => reject(transaction.error);
    });
  } finally {
    toClose?.close();
  }
};

/** 기기 저장소는 드물게 끝내 답하지 않는다. 그때는 실패로 쳐서 기다리던 일이 이어지게 한다. */
export function within<T>(promise: Promise<T>, ms: number): Promise<T> {
  return Promise.race([promise, new Promise<never>((_resolve, reject) => {
    setTimeout(() => reject(new Error(`no answer in ${ms}ms`)), ms);
  })]);
}

export const inStoreSoon: InStore = (mode, work) => within(inStore(mode, work), STORE_WAIT_MS);

/** key 가 같은 내 것을 지운다. `upto` 를 주면 그 번호까지만, `since` 를 주면 그 시각부터 넣은 것만 지운다. */
export function dropKey(store: IDBObjectStore, key: string, upto = Infinity, since = -Infinity): void {
  const subject = currentSubject();
  const cursors = store.openCursor();
  cursors.onsuccess = () => {
    const cursor = cursors.result;
    if (!cursor) return;
    const saved = cursor.value as SavedWrite;
    const mine = saved.key === key && saved.subject === subject;
    // 시각이 적혀 있지 않은 것도 지운다.
    if (mine && !(saved.id > upto) && !(saved.createdAt < since)) cursor.delete();
    cursor.continue();
  };
}

export function readAll(): Promise<SavedWrite[]> {
  return inStoreSoon<SavedWrite[]>('readonly', (store) => store.getAll());
}

export function remove(id: number): Promise<unknown> {
  return inStoreSoon('readwrite', (store) => { store.delete(id); });
}

/** 아직 남아 있는 것에만 표시한다. 그사이 지워진 것을 되살리지 않는다. */
export function mark(id: number, changes: Partial<SavedWrite>): Promise<unknown> {
  return inStoreSoon('readwrite', (store) => {
    const found = store.get(id);
    found.onsuccess = () => {
      if (found.result) store.put({ ...found.result, ...changes });
    };
  });
}

/** key 로 넣어 둔 내 것 가운데 가장 나중 것. */
export async function newest(key: string): Promise<SavedWrite | null> {
  const mine = (await readAll()).filter((saved) => saved.key === key && saved.subject === currentSubject());
  return mine.pop() ?? null;
}
