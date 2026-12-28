/** 줄을 펼쳤을 때 주문 상세를 읽어 채운다. 상세를 먼저 그리고 첨부는 뒤따라 읽는다. */
import { setHtml } from '../../shell/html';
import { readJson, readPayload } from './detail-data';
import type { Payload, Store } from './detail-data';
import { detailHtml, failed, FILES_NOT_LOADED, filesHtml, LOADING, NOT_LOADED } from './detail-parts';
import { readAttachments } from './shared-parts';
import type { Attachment } from './shared-parts';

/** 이 폭부터 좁은 화면으로 본다. */
const NARROW = 992;

function showFiles(box: HTMLElement, orderId: number, list: readonly Attachment[]): void {
  const count = box.querySelector(`#order-detail-attachments-count-${orderId}`);
  const slot = box.querySelector(`#order-detail-attachments-slot-${orderId}`);
  if (count) count.textContent = `${list.length}개`;
  if (slot) setHtml(slot, filesHtml(orderId, list));
}

function markDone(box: HTMLElement): void {
  box.dataset.loaded = '1';
  box.dataset.attachPhase = 'done';
  delete box.dataset.shellLoaded;
  delete box.dataset.attachError;
}

async function fillFiles(store: Store, box: HTMLElement, orderId: number, turn: number): Promise<void> {
  if (!box.isConnected) return;
  try {
    const answer = await readJson<unknown>(`/api/orders/${orderId}/attachments`, { success: false, attachments: [] });
    if (store.turns[orderId] !== turn || !box.isConnected) return;
    const list = readAttachments(answer);
    store.attachments[orderId] = list;
    showFiles(box, orderId, list);
    markDone(box);
  } catch (error) {
    if (store.turns[orderId] !== turn) return;
    console.warn('첨부를 불러오지 못했습니다:', orderId, error);
    const slot = box.querySelector(`#order-detail-attachments-slot-${orderId}`);
    if (slot) setHtml(slot, FILES_NOT_LOADED);
    box.dataset.attachPhase = 'error';
    box.dataset.attachError = '1';
  }
}

/** 상세와 함께 온 첨부. 함께 오지 않았으면 null 이다. */
function filesInPayload({ attachments }: Payload): Attachment[] | null {
  if (attachments === undefined) return null;
  return readAttachments(Array.isArray(attachments) ? { success: true, attachments } : attachments);
}

async function fillAll(store: Store, box: HTMLElement, orderId: number, turn: number): Promise<void> {
  if (!store.payloads[orderId]) setHtml(box, LOADING);
  const payload = await readPayload(store, orderId);
  if (!payload?.success) {
    setHtml(box, NOT_LOADED);
    return;
  }
  const files = filesInPayload(payload);
  store.attachments[orderId] = files ?? [];
  setHtml(box, detailHtml(orderId, payload.structured_data || {}, files, window.innerWidth <= NARROW));
  if (files) {
    markDone(box);
    return;
  }
  box.dataset.shellLoaded = '1';
  box.dataset.attachPhase = 'loading';
  await fillFiles(store, box, orderId, turn);
}

function nextTurn(store: Store, orderId: number): number {
  const turn = (store.turns[orderId] || 0) + 1;
  store.turns[orderId] = turn;
  return turn;
}

/** 다 읽었거나 읽는 중이면 아무 일도 하지 않는다. 첨부만 실패했으면 첨부만 다시 읽는다. */
export async function openDetail(root: HTMLElement, store: Store, orderId: number): Promise<void> {
  const box = root.querySelector<HTMLElement>(`#order-detail-content-${orderId}`);
  if (!box || box.dataset.loaded === '1') return;
  const { shellLoaded, attachPhase } = box.dataset;
  if (shellLoaded === '1' && attachPhase === 'loading') return;
  const turn = nextTurn(store, orderId);
  if (shellLoaded === '1' && attachPhase === 'error') {
    box.dataset.attachPhase = 'loading';
    delete box.dataset.attachError;
    await fillFiles(store, box, orderId, turn);
    return;
  }
  try {
    await fillAll(store, box, orderId, turn);
  } catch (error) {
    console.error('주문 상세를 불러오지 못했습니다:', error);
    setHtml(box, failed((error as Error).message));
  }
}
