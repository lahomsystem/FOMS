/** 끊긴 동안 누른 저장을 모아 두는 기기 저장소(IndexedDB). 옛 스크립트와 같은 저장소를 쓰므로 이름 · 판 · 칸 이름을 바꾸지 않는다. */

const DB_NAME = 'foms-offline-v1';
export const STORE = 'pending-writes';

export function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore(STORE, { keyPath: 'id', autoIncrement: true });
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** 지금 로그인한 사람. 로그인하지 않았으면 빈 글이다. */
export function currentSubject(): string {
  return document.getElementById('foms-sw-config')?.getAttribute('data-foms-subject') ?? '';
}
