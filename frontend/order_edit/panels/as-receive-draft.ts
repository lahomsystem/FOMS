/** AS 접수 창에 쓰던 글과 사진을 이 기기에 남긴다. */
import { offer } from '../../shell/hub';
import { erpAppendAsReceiveFiles } from '../shared/as-receive-files';

/** 이 기기에 남기는 접수 창의 내용. */
interface Draft {
    content: string;
    billing: string;
    amount: string;
    recurrence: boolean;
    installerFault: boolean;
    files: File[];
    key?: string;
    savedAt?: number;
}

/** 사진 차례를 바꾸는 도구가 붙은 미리보기 칸. */
type OrderedPreview = HTMLElement & { _asOrder?: { getFiles(): File[] } };

const DB_NAME = 'foms-as-receive-draft';
const STORE = 'drafts';
const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;
const SAVE_DELAY_MS = 400;

let dbPromise: Promise<IDBDatabase | null> | null = null;
let saveTimer: ReturnType<typeof setTimeout> | null = null;
let restoring = false;
let leavingBound = false;

function openDb(): Promise<IDBDatabase | null> {
    if (dbPromise) return dbPromise;
    dbPromise = new Promise(function (resolve) {
        try {
            if (!window.indexedDB) { resolve(null); return; }
            const req = window.indexedDB.open(DB_NAME, 1);
            req.onupgradeneeded = function () {
                if (!req.result.objectStoreNames.contains(STORE)) {
                    req.result.createObjectStore(STORE, { keyPath: 'key' });
                }
            };
            req.onsuccess = function () { resolve(req.result); };
            req.onerror = function () { resolve(null); };
            req.onblocked = function () { resolve(null); };
        } catch (_e) {
            // 저장 칸을 막아 둔 브라우저에서는 초안 없이 그냥 쓴다.
            resolve(null);
        }
    });
    return dbPromise;
}

function run<T>(mode: IDBTransactionMode, fn: (store: IDBObjectStore) => IDBRequest<T> | null): Promise<T | null> {
    return openDb().then(function (db) {
        if (!db) return null;
        return new Promise<T | null>(function (resolve) {
            try {
                const tx = db.transaction(STORE, mode);
                const result = fn(tx.objectStore(STORE));
                tx.oncomplete = function () { resolve(result && 'result' in result ? result.result : null); };
                tx.onerror = function () { resolve(null); };
                tx.onabort = function () { resolve(null); };
            } catch (_e) {
                // 저장에 실패해도 접수는 그대로 할 수 있어야 하니 조용히 넘긴다.
                resolve(null);
            }
        });
    });
}

function keyOf(orderId: number, mode: string): string {
    return `${orderId}:${mode}`;
}

function currentKey(): string {
    const orderId = window.__erpAsReceiveTargetId;
    const mode = window.__erpAsReceiveMode;
    if (!orderId || orderId <= 0 || !mode) return '';
    return keyOf(orderId, mode);
}

function byId<T extends HTMLElement = HTMLInputElement>(id: string): T | null {
    return document.getElementById(id) as T | null;
}

function currentFiles(): File[] {
    const previewEl = byId<OrderedPreview>('as-receive-preview');
    if (previewEl && previewEl._asOrder) return previewEl._asOrder.getFiles();
    const clip = window.__erpAsReceiveClipboardFiles;
    if (Array.isArray(clip) && clip.length) return clip.slice();
    const filesEl = byId('as-receive-files');
    return filesEl && filesEl.files ? Array.from(filesEl.files) : [];
}

const textOf = (id: string): string => byId(id)?.value || '';
const isChecked = (id: string): boolean => !!byId(id)?.checked;

function collect(): Draft {
    const billing = document.querySelector<HTMLInputElement>('input[name="as-receive-billing"]:checked');
    return {
        content: textOf('as-receive-content'),
        billing: billing ? billing.value : '',
        amount: textOf('as-receive-amount'),
        recurrence: isChecked('as-receive-recurrence'),
        installerFault: isChecked('as-receive-installer-fault'),
        files: currentFiles(),
    };
}

function isEmpty(state: Draft): boolean {
    return !state.content.trim() && !state.files.length && !state.amount && !state.recurrence && !state.installerFault;
}

function saveNow(): Promise<unknown> {
    if (restoring) return Promise.resolve(null);
    // 접수에 성공하면 접수 창 쪽에서 초안 표시를 비운다. 그 뒤에 창이 닫혀도 지난 글을 다시 남기지 않는다.
    if (window.__erpAsReceiveSubmitted === true || !window.__erpAsReceiveDraftKey) {
        return Promise.resolve(null);
    }
    const key = currentKey();
    if (!key) return Promise.resolve(null);
    const state = collect();
    if (isEmpty(state)) return run('readwrite', function (store) { return store.delete(key); });
    state.key = key;
    state.savedAt = Date.now();
    return run('readwrite', function (store) { return store.put(state); });
}

function scheduleSave(): void {
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(function () { saveTimer = null; saveNow(); }, SAVE_DELAY_MS);
}

/** 비용 구분을 고르고, 고른 것을 접수 창이 알아차리게 한다. */
function applyBilling(billing: string): void {
    const radios = Array.from(document.querySelectorAll<HTMLInputElement>('input[name="as-receive-billing"]'));
    const target = radios.find(function (r) { return r.value === billing && !r.disabled; });
    if (target) {
        target.checked = true;
        target.dispatchEvent(new Event('change', { bubbles: true }));
    }
}

function applyChecks(draft: Draft): void {
    const recurEl = byId('as-receive-recurrence');
    const recurWrap = byId<HTMLElement>('as-receive-recurrence-wrap');
    if (recurEl && recurWrap && !recurWrap.classList.contains('d-none')) {
        recurEl.checked = !!draft.recurrence;
    }
    const faultEl = byId('as-receive-installer-fault');
    if (faultEl) faultEl.checked = !!draft.installerFault;
}

function apply(draft: Draft): void {
    const contentEl = byId<HTMLTextAreaElement>('as-receive-content');
    if (contentEl && typeof draft.content === 'string') contentEl.value = draft.content;
    applyBilling(draft.billing);
    // 비용 구분을 고른 뒤라야 금액 칸이 열려 있다.
    const amountEl = byId('as-receive-amount');
    if (amountEl && !amountEl.disabled && draft.amount) amountEl.value = draft.amount;
    applyChecks(draft);
    const files = Array.isArray(draft.files) ? draft.files : [];
    if (files.length) erpAppendAsReceiveFiles(files);
}

/**
 * 그 주문과 접수 방식의 초안이 있으면 창 칸에 되살린다. 창을 열고 칸을 비운 바로 뒤에 부른다.
 * 되살렸으면 true 를 돌려준다.
 */
function restore(orderId: number, mode: string): Promise<boolean> {
    const key = keyOf(orderId, mode);
    return run('readonly', function (store) { return store.get(key) as IDBRequest<Draft | undefined>; }).then(function (draft) {
        if (!draft) return false;
        if (!draft.savedAt || Date.now() - draft.savedAt > MAX_AGE_MS) {
            run('readwrite', function (store) { return store.delete(key); });
            return false;
        }
        if (currentKey() !== key || window.__erpAsReceiveSubmitted === true) return false;
        restoring = true;
        try { apply(draft); } finally { restoring = false; }
        return true;
    });
}

/** 접수에 성공한 뒤 그 주문의 초안을 접수 방식 가릴 것 없이 지운다. */
function clear(orderId: number): Promise<unknown> {
    if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
    const prefix = `${orderId}:`;
    return run('readwrite', function (store) {
        ['new', 'edit', 'reintake'].forEach(function (mode) { store.delete(prefix + mode); });
        return null;
    });
}

/** 접수 창을 연 채 페이지를 벗어나면 적던 글을 남긴다. 창은 화면을 갈아 끼울 때마다 새것이라 그때그때 찾는다. */
function saveIfOpen(): void {
    if (byId<HTMLElement>('asReceiveModal')?.classList.contains('show')) saveNow();
}

function bind(): void {
    const modalEl = byId<HTMLElement>('asReceiveModal');
    if (!modalEl || modalEl.dataset.asDraftBound === '1') return;
    modalEl.dataset.asDraftBound = '1';
    modalEl.addEventListener('input', scheduleSave);
    modalEl.addEventListener('change', scheduleSave);
    modalEl.addEventListener('hidden.bs.modal', function () {
        if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
        saveNow();
    });
    if (leavingBound) return;
    leavingBound = true;
    window.addEventListener('pagehide', saveIfOpen); // perf-ok: 위 leavingBound 표시로 탭마다 한 번만 묶는다
}

export function startAsReceiveDraft(): void {
  // 옛 스크립트는 화면에 다시 실릴 때마다 저장 칸 연결과 기다리던 저장 표시를 새로 잡았다.
  dbPromise = null;
  saveTimer = null;
  restoring = false;

  offer('fomsAsReceiveDraft', {
      restore: restore,
      clear: clear,
      scheduleSave: scheduleSave,
  }, { forOldScripts: true });

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  else bind();
}
