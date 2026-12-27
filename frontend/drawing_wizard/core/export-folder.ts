/** 저장할 폴더를 고르고 기억하기. */
import { exportFolderName, exportSheetFilename } from './export';
import { eachSheetToBlob } from './sheet-png';
import { wiz } from './state';
import { switchSheet } from './tabs';
import { toast } from './toast';

/** 고른 폴더. 권한 묻기는 일부 브라우저에만 있다. */
interface ExportDir extends FileSystemDirectoryHandle {
  requestPermission?(options: { mode: 'readwrite' }): Promise<PermissionState>;
}

declare global {
  interface Window {
    /** 폴더 고르는 창. 일부 브라우저에만 있다. */
    showDirectoryPicker?: (options: { mode: 'readwrite'; id: string; startIn: 'documents' }) => Promise<ExportDir>;
  }
}

/* 고른 폴더를 브라우저의 저장소(IndexedDB)에 넣어 두면 다음부터 고르는 창 없이 그 폴더에 바로 쓴다.
   브라우저를 껐다 켜면 권한만 다시 묻는다. */
const DIR_DB_NAME = 'foms-dws-export';
const DIR_STORE = 'handles';
const DIR_KEY = 'exportDir';
export let savedDirHandle: ExportDir | null = null; // 화면을 띄울 때 미리 읽는다. 누른 뒤에 읽으면 브라우저가 고르는 창을 막는다

function openDirDb(): Promise<IDBDatabase> {
  return new Promise(function (resolve, reject) {
    if (!window.indexedDB) { reject(new Error('indexedDB 미지원')); return; }
    const req = window.indexedDB.open(DIR_DB_NAME, 1);
    req.onupgradeneeded = function () {
      const db = req.result;
      if (!db.objectStoreNames.contains(DIR_STORE)) { db.createObjectStore(DIR_STORE); }
    };
    req.onsuccess = function () { resolve(req.result); };
    req.onerror = function () { reject(req.error || new Error('indexedDB 열기 실패')); };
  });
}

/** 저장소를 열어 한 가지 일을 하고 닫는다. */
function withDirStore<T>(mode: IDBTransactionMode, fn: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  return openDirDb().then(function (db) {
    return new Promise<T>(function (resolve, reject) {
      const tx = db.transaction(DIR_STORE, mode);
      const req = fn(tx.objectStore(DIR_STORE));
      req.onsuccess = function () { resolve(req.result); };
      req.onerror = function () { reject(req.error || new Error('indexedDB 요청 실패')); };
      tx.oncomplete = function () { db.close(); };
    });
  });
}

/** 기억해 둔 폴더를 읽어 메뉴에 보인다. */
export function loadSavedDirHandle(): void {
  if (typeof window.showDirectoryPicker !== 'function') { renderExportDirRow(); return; }
  withDirStore<ExportDir | undefined>('readonly', function (store) { return store.get(DIR_KEY); })
    .then(function (handle) {
      savedDirHandle = (handle && typeof handle.getFileHandle === 'function') ? handle : null;
      renderExportDirRow();
    }, function (err: Error | null) {
      console.warn('[dws] export dir load', err);
      renderExportDirRow();
    });
}

/** 폴더를 기억한다. 실패하면 다음에 다시 물어볼 뿐, 이번 내보내기는 그대로 한다. */
function rememberDirHandle(handle: ExportDir): Promise<unknown> {
  savedDirHandle = handle;
  renderExportDirRow();
  return withDirStore('readwrite', function (store) { return store.put(handle, DIR_KEY); })
    .catch(function (err: Error | null) { console.warn('[dws] export dir save', err); });
}

function forgetDirHandle(): Promise<unknown> {
  savedDirHandle = null;
  renderExportDirRow();
  return withDirStore('readwrite', function (store) { return store.delete(DIR_KEY); })
    .catch(function (err: Error | null) { console.warn('[dws] export dir clear', err); });
}

/** 메뉴의 '저장 폴더' 줄을 고쳐 쓴다. 폴더에 쓸 수 없는 브라우저면 숨긴다. */
function renderExportDirRow(): void {
  const row = document.getElementById('dws-export-dir');
  const name = document.getElementById('dws-export-dir-name');
  const btn = document.getElementById('dws-btn-export-dir-change');
  if (!row || !name || !btn) { return; }
  if (typeof window.showDirectoryPicker !== 'function') { row.hidden = true; return; }
  row.hidden = false;
  name.textContent = savedDirHandle ? (savedDirHandle.name || '선택한 폴더') : '매번 물어봄';
  name.title = savedDirHandle
    ? ('일괄 내보내기가 이 폴더에 바로 저장합니다: ' + (savedDirHandle.name || ''))
    : '아직 지정하지 않았습니다 — 처음 내보낼 때 한 번만 고르면 기억합니다.';
  btn.textContent = savedDirHandle ? '바꾸기' : '지정';
}

/** 폴더에 써도 되는지 묻는다. 단추를 누른 그 순간에 불러야 한다. */
export function ensureDirPermission(handle: ExportDir | null): Promise<boolean> {
  if (!handle || typeof handle.requestPermission !== 'function') { return Promise.resolve(true); }
  return Promise.resolve(handle.requestPermission({ mode: 'readwrite' }))
    .then(function (state) { return state === 'granted'; })
    .catch(function (err: Error | null) { console.warn('[dws] export dir permission', err); return false; });
}

/** 폴더를 고르게 하고, 기억하고, 그 폴더에 내보낸다. */
export function pickDirThenExport(): void {
  openDirectoryPicker().then(function (dirHandle) {
    if (!dirHandle) { return; }
    rememberDirHandle(dirHandle);
    exportAllToDirectory(dirHandle);
  });
}

/** 폴더 고르는 창을 연다. 고르지 않았거나 막혔으면 까닭을 알리고 null 을 준다. */
function openDirectoryPicker(): Promise<ExportDir | null> {
  return window.showDirectoryPicker!({ mode: 'readwrite', id: 'dwsExport', startIn: 'documents' })
    .catch(function (err: Error | null) {
      if (err && err.name === 'AbortError') {
        // 사람이 취소한 것과 브라우저가 바탕화면 같은 폴더를 막은 것이 똑같이 와서, 두 경우를 함께 안내한다.
        toast('폴더 선택이 취소되었거나 차단되었습니다. 바탕화면·OneDrive·시스템 폴더는 브라우저가 막습니다 — C:\\도면 같은 일반 폴더를 만들어 지정하세요.', undefined);
        return null;
      }
      console.warn('[dws] export dir picker', err);
      toast('폴더를 열지 못했습니다: ' + ((err && err.message) || '알 수 없는 오류'), undefined);
      return null;
    });
}

/** 내보내지 않고 저장할 폴더만 새로 고른다. */
export function changeExportDir(): void {
  if (typeof window.showDirectoryPicker !== 'function') { return; }
  openDirectoryPicker().then(function (dirHandle) {
    if (!dirHandle) { return; }
    rememberDirHandle(dirHandle);
    toast('저장 폴더를 "' + (dirHandle.name || '선택한 폴더') + '"(으)로 기억했습니다.', undefined);
  });
}

/** 폴더 안에 날짜와 고객 이름으로 폴더를 하나 만들고 시트마다 PNG 를 넣는다. */
export function exportAllToDirectory(dirHandle: ExportDir): void {
  const origIdx = wiz.current;
  const folderName = exportFolderName();
  Promise.resolve(dirHandle.getDirectoryHandle(folderName, { create: true })).then(function (custDir) {
    return eachSheetToBlob(function (blob, sheet, i) {
      return custDir.getFileHandle(exportSheetFilename(sheet, i), { create: true })
        .then(function (fh) { return fh.createWritable(); })
        .then(function (writable) {
          return Promise.resolve(writable.write(blob)).then(function () { return writable.close(); });
        });
    }, '일괄 내보내기').then(function (res) {
      switchSheet(origIdx);
      const where = (dirHandle.name ? dirHandle.name + '\\' : '') + folderName;
      if (res.fail.length) {
        toast('일괄 내보내기 완료 · ' + res.ok + '/' + res.total + ' 성공, ' + res.fail.length + '건 실패', undefined);
      } else {
        toast('일괄 내보내기 완료 · "' + where + '" 폴더에 ' + res.total + '개 저장', undefined);
      }
    });
  }).catch(function (err: Error | null) {
    switchSheet(origIdx);
    console.warn('[dws] export-all', err);
    // 기억한 폴더가 사라졌거나 권한이 끊겼다. 잊어버리고 다음에 다시 묻는다.
    if (err && (err.name === 'NotFoundError' || err.name === 'NotAllowedError')) {
      forgetDirHandle();
      toast('기억한 폴더를 쓸 수 없습니다(이동·삭제·권한 해제). 폴더를 다시 지정하세요.', undefined);
      return;
    }
    toast('일괄 내보내기 실패: ' + ((err && err.message) || '알 수 없는 오류'), undefined);
  });
}
