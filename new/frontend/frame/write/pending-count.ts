/** 기기에 남은 내 저장의 수. 같은 기기를 쓴 다른 사람 것은 세지 않는다. */

import { currentSubject, openDb, STORE } from './device-db';
import type { SavedWrite } from './device-types';

function readAll(db: IDBDatabase): Promise<SavedWrite[]> {
  return new Promise((resolve, reject) => {
    const request = db.transaction(STORE, 'readonly').objectStore(STORE).getAll();
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** 읽지 못하면 0 이다. 수를 못 보여 줘도 저장에는 지장이 없다. */
export async function pendingCount(): Promise<number> {
  if (!('indexedDB' in window)) return 0;
  const subject = currentSubject();
  try {
    return (await readAll(await openDb())).filter((saved) => saved.subject === subject).length;
  } catch {
    return 0;
  }
}
