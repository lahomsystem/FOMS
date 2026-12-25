/** 이 기기에 남긴 저장본을 읽고 지운다. */
import { isErpOrderDraftMode } from '../shared/order-id';
import { isEditPayloadDirty } from './baseline';
import { type FormPayload, collectPayload, draftToken, hasMeaningfulContent } from './collect';
import { loading, suspended } from './hold';
import { showIndicator } from './restore';

/** 이 기기에 남긴 저장본(작업본) 하나. */
export interface KeptWork {
  /** 작업본의 형식 번호. 없으면 옛 화면이 남긴 것이다(isOldFalseEditSnap). */
  format?: number;
  ts: number;
  order_id: number;
  edit?: boolean;
  /** 어느 버전의 주문을 보고 고쳤는지. 이어쓰기를 누르면 이 번호로 저장한다(showRestoreBanner). */
  base_version?: number | null;
  /** 그때 서버 단계. 작업본의 단계와 같으면 단계는 안 건드린 것이다(restoredStage). */
  base_stage?: string | null;
  payload: FormPayload;
}

const LS_KEY_PREFIX = 'foms:erp-add-autosave:v1';
const LEGACY_LS_KEY = LS_KEY_PREFIX;

export const EDIT_SNAP_FORMAT = 2;
// 답을 기다리는 작업본은 새것부터 이만큼만 둔다.
export const MAX_WAITING_SNAPS = 3;

/** 컴퓨터를 함께 쓰는 곳에서 다음 사람이 앞사람의 글을 보지 않게, 저장 자리를 직원마다 따로 둔다. */
function resolveCurrentUserId(): string {
  const cfg = document.getElementById('erp-order-config');
  if (!cfg) return '';
  const raw = (cfg.getAttribute('data-current-user-id') || '').trim();
  return raw && /^\d+$/.test(raw) ? raw : '';
}

function localStorageKey(): string {
  const uid = resolveCurrentUserId();
  return uid ? LS_KEY_PREFIX + ':u' + uid : LS_KEY_PREFIX + ':anon';
}

/** 직원을 가리지 않고 적던 옛 자리를 지운다. */
export function purgeLegacyLocalStorage(): void {
  removeKey(LEGACY_LS_KEY);
}

/** 새 주문을 쓰는 화면인가. */
export function isAddDraftMode(): boolean {
  return isErpOrderDraftMode() && !!window.ERP_ORDER_ENABLED;
}

// 저장된 주문을 고칠 때는 이 기기에만 적어 두고, 다시 열면 이어쓸지 묻는다. 글자를 칠 때마다 서버의 주문을 고치면
// 덜 쓴 내용이 현황판에 뜨고 단계가 저절로 넘어간다. 주문은 [저장]을 눌러야 바뀐다.
export function resolvedEditOrderId(): number {
  const id = parseInt(String(window.ORDER_ID || '0'), 10) || 0;
  if (id > 0) return id;
  const card = document.querySelector('.card[data-erp-order-id]');
  return Math.max(parseInt(card?.getAttribute('data-erp-order-id') || '0', 10) || 0, 0);
}

export function isEditMode(): boolean {
  return !!window.ERP_ORDER_ENABLED && !isErpOrderDraftMode() && resolvedEditOrderId() > 0;
}

function editLocalStorageKey(): string {
  const uid = resolveCurrentUserId();
  return LS_KEY_PREFIX + ':edit:' + (uid ? 'u' + uid : 'anon') + ':o' + resolvedEditOrderId();
}

/** 이 화면이 고치는 내용을 적는 자리. 새 주문은 사용자마다 하나, 저장된 주문은 주문마다 하나다. */
export function workStorageKey(): string {
  return isEditMode() ? editLocalStorageKey() : localStorageKey();
}

export function waitingStorageKey(): string {
  return workStorageKey() + ':waiting';
}

export function readJson<T>(key: string): T | null {
  try {
    return JSON.parse(localStorage.getItem(key) || 'null');
  } catch (e) {
    return null;
  }
}

export function removeKey(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch (e) {
    // 브라우저가 저장을 막아 둔 기기다. 적힌 것도 없다.
  }
}

/**
 * 이 화면이 적은 작업본인가. 작업본에는 화면을 열 때마다 새로 짓는 표식(draft_token)이 함께 적힌다.
 * 아니면 남의 것(지난번 · 다른 창)이라, 답을 받기 전에는 지우지 않는다.
 */
export function isMine(snap: KeptWork | null): boolean {
  return !!(snap && snap.payload) && snap.payload.draft_token === draftToken();
}

/** 이 화면이 적어 둔 편집 작업본을 지운다. */
export function clearEditLocal(): void {
  if (isMine(readJson<KeptWork>(editLocalStorageKey()))) removeKey(editLocalStorageKey());
}

/** 답을 기다리는 작업본을 브라우저에 적는다. 적었으면 true. */
export function writeWaiting(snaps: KeptWork[]): boolean {
  if (!snaps.length) {
    removeKey(waitingStorageKey());
    return true;
  }
  try {
    localStorage.setItem(waitingStorageKey(), JSON.stringify(snaps));
    return true;
  } catch (e) {
    return false;
  }
}

/** 저장된 주문에서 고치던 내용을 이 기기에 적는다. 고친 것이 없으면 적어 둔 것을 지운다. */
export function saveEditLocal(): void {
  if (suspended) return;
  if (!isEditMode()) return;
  const payload = collectPayload();
  if (!isEditPayloadDirty(payload)) {
    clearEditLocal();
    return;
  }
  try {
    const snap: KeptWork = {
      format: EDIT_SNAP_FORMAT,
      ts: Date.now(),
      order_id: resolvedEditOrderId(),
      edit: true,
      base_version: window.__erpLastMutationVersion,
      base_stage: window.__erpLastStructuredData?.workflow?.stage,
      payload,
    };
    localStorage.setItem(editLocalStorageKey(), JSON.stringify(snap));
    showIndicator('✓ 자동저장됨');
  } catch (e) {
    // 저장 공간이 찼거나 브라우저가 막았다. [저장]은 그대로 된다.
  }
}

/** 새 주문에 쓰던 내용을 이 기기에 적는다. */
export function saveLocal(): void {
  if (suspended || loading) return;
  try {
    const payload = collectPayload();
    if (!hasMeaningfulContent(payload)) {
      // 빈 폼이면 이 화면이 적은 것을 지운다. 답을 안 한 안내의 작업본은 남긴다.
      if (isMine(readLocal())) clearLocal();
      return;
    }
    const snap: KeptWork = { ts: Date.now(), order_id: window.ORDER_ID || 0, payload };
    localStorage.setItem(localStorageKey(), JSON.stringify(snap));
  } catch (e) {
    // 저장 공간이 찼거나 브라우저가 막았다. 새 주문은 서버 초안에도 적는다.
  }
}

export function readLocal(): KeptWork | null {
  const snap = readJson<KeptWork>(localStorageKey());
  return snap && snap.payload ? snap : null;
}

export function clearLocal(): void {
  removeKey(localStorageKey());
}
