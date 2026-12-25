/** 쓰던 주문서를 저절로 저장한다. */
import { ask } from '../../shell/hub';
import { erpSetOrderId } from '../shared/order-id';
import { editBaselineJson, isEditPayloadDirty } from './baseline';
import { type FormPayload, collectPayload, hasItemPricing, hasMeaningfulContent } from './collect';
import { loading, setSuspended, suspended } from './hold';
import { isAddDraftMode, isEditMode, saveEditLocal, saveLocal } from './kept';
import { showIndicator } from './restore';

export { captureEditBaseline, editBaselineJson, isEditPayloadDirty } from './baseline';
export { showRestoreBanner } from './resume';
export { collectWaiting, offerWaiting, waiting } from './waiting';

const LOCAL_DEBOUNCE_MS = 700;
const SERVER_DEBOUNCE_MS = 2500;
const AUTOSAVE_URL = '/api/orders/erp/draft/autosave';
export const GET_DRAFT_URL = '/api/orders/erp/draft';

interface DraftAnswer {
  success?: boolean;
  order_id?: number | null;
  mutation_version?: number | null;
}

export let localTimer: ReturnType<typeof setTimeout> | undefined;
export let serverTimer: ReturnType<typeof setTimeout> | undefined;
let lastServerJson: string | null = null;
/** 저장이 서버에 가지 못했다. 다시 이어지거나 화면을 다시 볼 때 그때의 양식으로 한 번 더 저장한다. */
export let unsent = false;
/** 서버 초안에 적는 중인 요청이 모두 끝나면 끝나는 약속. */
let serverSaving: Promise<unknown> = Promise.resolve();
/** 저장 단추를 누른 뒤 저장이 끝나기 전에 사람이 더 썼는가. */
export let typedWhileSaving = false;

export function markSaving(): void {
  typedWhileSaving = false;
}

export function stopTimers(): void {
  clearTimeout(localTimer);
  clearTimeout(serverTimer);
}

/** 서버에 보낸 글을 잊는다. 다음에는 같은 글이라도 다시 보낸다. */
export function forgetSent(): void {
  lastServerJson = null;
  unsent = false;
}

/** 앞서 보낸 것과 같은지 견줄 때 쓰는 글. */
function serverPayloadJson(payload: FormPayload): string {
  return JSON.stringify(payload);
}

/** 서버에 보낼 글. 쓰고 있는 초안 번호를 함께 싣는다 — 번호가 없으면 서버는 지난번에 쓰던 초안을 덮지 않고 새 초안을 만든다. */
function serverBody(payload: FormPayload, extra?: { csrf_token: string }): string {
  return JSON.stringify({ ...payload, order_id: window.ORDER_ID || 0, ...extra });
}

function postDraft(body: string, options?: { keepalive: true }): Promise<Response> {
  return fetch(AUTOSAVE_URL, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body,
    ...options,
  });
}

/** 서버가 초안을 적었다. 초안의 번호와 버전을 이어받는다. */
function takeSavedDraft(data: DraftAnswer, askedId: number): void {
  // 처음 만든 초안이거나, 이어쓰던 초안이 그사이 치워져 새로 만든 초안이다.
  if (data.order_id && data.order_id !== askedId && (window.ORDER_ID || 0) === askedId) {
    erpSetOrderId(data.order_id);
    if (askedId) window.__erpLastMutationVersion = null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
  }
  // [저장]을 처음 누를 때 함께 보낼 번호다. 이미 번호가 있으면 덮지 않는다.
  if (typeof data.mutation_version === 'number' && typeof window.__erpLastMutationVersion !== 'number') {
    window.__erpLastMutationVersion = data.mutation_version; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
  }
  showIndicator('✓ 자동저장됨');
}

/** 새 주문의 지금 양식을 서버 초안에 적는다. 다 적으면 끝나는 약속을 돌려준다. */
export function saveServer(): Promise<unknown> {
  if (suspended || loading || !isAddDraftMode()) return Promise.resolve();
  const payload = collectPayload();
  if (!hasMeaningfulContent(payload) && !(Number(window.ORDER_ID) > 0)) return Promise.resolve();
  const json = serverPayloadJson(payload);
  if (json === lastServerJson) return serverSaving; // 바뀐 것이 없으면 보내지 않는다
  lastServerJson = json;
  const askedId = window.ORDER_ID || 0;
  const sent = postDraft(serverBody(payload))
    .then((res): Promise<DraftAnswer | null> => res.json())
    .then((data) => {
      unsent = !data?.success;
      if (data?.success) takeSavedDraft(data, askedId);
      else lastServerJson = null; // 못 적었으면 다음에 고칠 때 다시 보낸다
    })
    .catch(() => {
      lastServerJson = null;
      unsent = true;
    });
  serverSaving = Promise.all([serverSaving, sent]);
  return serverSaving;
}

/** 못 보낸 저장이 있으면 지금 양식으로 다시 저장한다. */
export function resendUnsent(): void {
  if (!unsent) return;
  clearTimeout(serverTimer);
  saveServer();
}

/** 화면을 떠날 때 새 주문의 양식을 서버로 띄워 보낸다. 답은 기다리지 않는다. */
export function beaconFlush(): void {
  if (suspended || loading) return;
  if (!isAddDraftMode()) return;
  const payload = collectPayload();
  if (!hasMeaningfulContent(payload) && !(Number(window.ORDER_ID) > 0)) return;
  try {
    if (navigator.sendBeacon) {
      // sendBeacon 은 머리글을 못 실어 CSRF 토큰을 본문에 넣는다(서버가 본문의 csrf_token 도 받는다).
      const body = serverBody(payload, { csrf_token: ask<() => string>('fomsCsrfToken')?.() ?? '' });
      navigator.sendBeacon(AUTOSAVE_URL, new Blob([body], { type: 'application/json' }));
      return;
    }
  } catch (e) {
    // 이렇게 못 보내면 아래 방법으로 보낸다.
  }
  try {
    postDraft(serverBody(payload), { keepalive: true });
  } catch (e) {
    // 이미 떠나는 화면이라 알릴 곳이 없다. 이 기기에 적은 것이 남는다.
  }
}

/** 고칠 때마다 부른다. 잠깐 손을 멈추면 저장한다. */
export function schedule(): void {
  // 저장한 뒤 멈춰 두었어도 사람이 다시 고치면 풀린다.
  setSuspended(false);
  typedWhileSaving = true;
  if (isAddDraftMode()) {
    stopTimers();
    localTimer = setTimeout(saveLocal, LOCAL_DEBOUNCE_MS);
    serverTimer = setTimeout(saveServer, SERVER_DEBOUNCE_MS);
  } else if (isEditMode()) {
    clearTimeout(localTimer);
    localTimer = setTimeout(saveEditLocal, LOCAL_DEBOUNCE_MS);
  }
}

/**
 * 저장하지 않은 것이 있나. 있으면 탭으로 돌아왔을 때 폼을 서버의 내용으로 덮지 않는다.
 * 단가 묶음이 붙은 주문은 열어 보기만 해도 true 다. 그래야 탭을 오갈 때 폼을 다시 그리지 않아 펼쳐 둔
 * 제품과 쓰던 할인 줄이 남고, 푸시가 먼저 저장해서 다른 직원이 고쳤는지 서버가 본다.
 */
export function isDirty(): boolean {
  try {
    const payload = collectPayload();
    if (isEditMode()) return isEditPayloadDirty(payload) || (!!editBaselineJson && hasItemPricing(payload));
    if (isAddDraftMode()) return serverPayloadJson(payload) !== lastServerJson;
  } catch (e) {
    // 폼을 못 읽는 화면에는 지킬 글도 없다.
  }
  return false;
}
