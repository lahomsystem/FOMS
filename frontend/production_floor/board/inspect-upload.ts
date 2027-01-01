/** 검수 사진을 서버에서 받고, 올리고, 지운다. */

import { reasonText } from '../../shell/api';
import { ask, offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import { shrink } from '../lib/shrink';
import { CAM, drawCells } from './inspect-upload-cells';
import { type Draft, type FreshPhoto, type Photo, type SavedPhoto, isDirty } from './inspect-upload-draft';

interface Answer {
  photo?: SavedPhoto;
  photos?: SavedPhoto[];
}

interface Body {
  success?: boolean;
  error?: string;
  data?: Answer & { code?: string };
}

/** 카드에 저장된 사진을 적는다. */
export type Store = (card: Element, photos: SavedPhoto[]) => void;

export interface InspectUpload {
  CAM: string;
  list: (card: Element) => Promise<Answer>;
  erase: (id: string) => Promise<void>;
  flush: (draft: Draft, store: Store) => Promise<void>;
  dirty: (draft: Draft) => boolean;
  draw: (draft: Draft, save: HTMLElement | null) => void;
}

/** 검수 사진 화면은 이 부품과 늘 함께 실린다. */
export const inspectUpload = (): InspectUpload => ask<InspectUpload>('FomsInspectUpload') as InspectUpload;

const API = '/api/production/inspect-photos';
const OFFLINE = '연결이 끊겨 저장하지 못했어요. 다시 연결되면 한 번 더 눌러 주세요.';
const SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
const WAIT_MS = 20_000;
const UPLOAD_WAIT_MS = 60_000;

async function request(url: string, options: RequestInit): Promise<Answer> {
  const response = await fetch(url, { credentials: 'same-origin', ...options }).catch(() => { throw new Error(OFFLINE); });
  if (response.status === 413) throw new Error('사진이 너무 커요. 크기를 줄여 올려 주세요.');
  const body = await response.json().catch(() => null) as Body | null;
  if (response.ok && body?.success === true) return body.data || {};
  throw Object.assign(new Error(reasonText(body?.error) || '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'), { code: body?.data?.code });
}

/** 본문까지 제때 오지 않으면 끊고 알린다. 그 뒤에 온 답은 버린다. */
async function call(url: string, options: RequestInit = {}, wait = WAIT_MS): Promise<Answer> {
  const stop = new AbortController();
  let clock = 0;
  const late = new Promise<never>((_resolve, reject) => {
    clock = window.setTimeout(() => {
      reject(new Error(SLOW));
      stop.abort();
    }, wait);
  });
  try {
    return await Promise.race([request(url, { signal: stop.signal, ...options }), late]);
  } finally {
    window.clearTimeout(clock);
  }
}

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `insp-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

async function upload(card: Element, photo: FreshPhoto): Promise<SavedPhoto> {
  photo.key = photo.key || newKey();
  const file = await shrink(photo.file);
  const form = new FormData();
  form.append('order_id', attr(card, 'data-order-id'));
  form.append('drawing_key', attr(card, 'data-key'));
  form.append('file', file, file.name);
  const data = await call(API, { method: 'POST', body: form, headers: { 'Idempotency-Key': photo.key } }, UPLOAD_WAIT_MS);
  return data.photo as SavedPhoto;
}

async function erase(id: string): Promise<void> {
  try {
    await call(`${API}/${encodeURIComponent(id)}`, { method: 'DELETE' });
  } catch (error) {
    // 다른 사람이 먼저 지웠으면 지운 것과 같다.
    if ((error as { code?: string }).code !== 'NOT_FOUND') throw error;
  }
}

const isSaved = (photo: Photo): photo is SavedPhoto => !photo.fresh;

const firstFresh = ({ items }: Draft): FreshPhoto | undefined => items.find((photo): photo is FreshPhoto => !isSaved(photo));

/**
 * 새 사진을 한 장씩 다 올린 뒤에 뺀 사진을 지운다. 올리다 끊겨도 있던 사진이 먼저 없어지지 않는다.
 * 한 장이 끝날 때마다 적어 두므로 다시 누르면 남은 것만 한다.
 */
async function flush(draft: Draft, store: Store): Promise<void> {
  draft.sent = true;
  const { card, items, removed } = draft;
  const write = (): void => store(card, items.filter(isSaved).concat(removed));
  for (let fresh = firstFresh(draft); fresh; fresh = firstFresh(draft)) {
    const photo = await upload(card, fresh);
    items[items.indexOf(fresh)] = photo;
    URL.revokeObjectURL(fresh.url);
    write();
  }
  for (let out = removed[0]; out; out = removed[0]) {
    await erase(out.id);
    removed.shift();
    write();
  }
}

/** 이 도면에 저장된 사진을 받는다. */
function list(card: Element): Promise<Answer> {
  return call(`${API}?order_id=${encodeURIComponent(attr(card, 'data-order-id'))}&drawing_key=${encodeURIComponent(attr(card, 'data-key'))}`);
}

export function startInspectUpload(): void {
  offer<InspectUpload>('FomsInspectUpload', { CAM, list, erase, flush, dirty: isDirty, draw: drawCells });
}
