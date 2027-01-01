/** 지금 고르고 있는 검수 사진. 올리기 창과 [검수 완료] 창 가운데 한 번에 하나만 연다. */

import { ask } from '../../shell/hub';
import { attr, readText } from '../lib/dom';
import { root } from '../lib/home';
import { words } from '../lib/links';
import { inspectUpload } from './inspect-upload';
import type { Draft, Photo, SavedPhoto } from './inspect-upload-draft';
import { readPhotos, storePhotos } from './inspect-photos-card';

/** 출고 · 시공 화면과 같이 쓰는 사진 크게 보기. */
interface Viewer {
  open: (options: {
    host: HTMLElement;
    at: number;
    opener: HTMLElement | null;
    /** 있을 때만 [사진 지우기]가 보인다. */
    onDelete: ((index: number) => void) | null;
    photos: (Photo & { title: string; sub: string })[];
  }) => void;
  close: (keepFocus?: boolean) => void;
  box: () => HTMLElement | null;
}
export const photoViewer = (): Viewer | null => ask<Viewer>('FomsInspectViewer');

/** 도면 카드의 확인 창. */
export const confirmBox = document.getElementById('foms-part-confirm-modal');
/** 사진 올리기 창. */
export const upBox = root?.querySelector<HTMLElement>('[data-pp-insp-up]') ?? null;

export let draft: Draft | null = null;

export function drawDraft(): void {
  const now = draft as Draft;
  inspectUpload().draw(now, now.fin ? null : (upBox as HTMLElement).querySelector<HTMLElement>('[data-pp-insp-save]'));
}

/** 고른 사진을 버리고 사진 칸을 비운다. */
export function dropDraft(): void {
  if (!draft) return;
  for (const photo of draft.items) if (photo.fresh) URL.revokeObjectURL(photo.url);
  draft.box.hidden = true;
  draft.box.textContent = '';
  draft = null;
  confirmBox?.classList.remove('is-insp');
}

/** 아직 저장하지 않은 사진이 있는지. 화면을 떠나기 전에 묻는 쪽이 부른다. */
export const hasUnsaved = (): boolean => root.isConnected && !!draft && inspectUpload().dirty(draft);

/** 저장하지 않은 사진이 있으면 닫기 전에 묻는다. 닫아도 되면 true. */
export function mayClose(): boolean {
  const text = '저장하지 않은 사진이 있어요. 저장하지 않고 닫을까요?';
  return !draft || draft.busy || !inspectUpload().dirty(draft) || window.confirm(words()?.text?.(text) ?? text);
}

/** 받은 목록에 그사이 고른 사진을 더하고 뺀 사진을 뺀다. */
function merge(mine: Draft, photos: SavedPhoto[]): void {
  const out = new Set(mine.removed.map(({ id }) => id));
  mine.removed = photos.filter(({ id }) => out.has(id));
  mine.items = [...photos.filter(({ id }) => !out.has(id)), ...mine.items.filter((photo) => photo.fresh)];
}

/** 다른 태블릿이 그사이 올린 사진까지 받는다. */
async function refresh(mine: Draft): Promise<void> {
  try {
    const { photos } = await inspectUpload().list(mine.card);
    if (draft !== mine || mine.sent) return;
    merge(mine, photos || []);
    storePhotos(mine.card, photos || []);
    drawDraft();
  } catch (error) {
    console.warn('[inspect-photos] list', error);
  }
}

/** 카드에 적힌 사진으로 먼저 그린다. */
export function beginDraft(card: HTMLElement, box: HTMLElement, more: Pick<Draft, 'fin' | 'pending'>): void {
  dropDraft();
  draft = { card, box, items: (readPhotos(card)?.photos ?? []).slice(), removed: [], busy: false, ...more };
  drawDraft();
  void refresh(draft);
}

export function openViewer(card: Element, photos: Photo[], at: number, opener: HTMLElement | null, onDelete: ((index: number) => void) | null = null): void {
  const title = `${readText(card, '.fph-dr__nm b')} #${attr(card, 'data-order-id')}`;
  const sub = [readText(card, '.pp-no'), readText(card, '.pp-item')].filter(Boolean).join(' · ');
  photoViewer()?.open({ host: root, at, opener, onDelete, photos: photos.map((photo) => ({ ...photo, title, sub })) });
}
