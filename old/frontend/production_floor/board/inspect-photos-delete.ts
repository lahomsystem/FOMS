/** 제작 완료한 주문의 검수 사진을 크게 보고, 관리자면 지운다. */

import { root } from '../lib/home';
import { inspectUpload } from './inspect-upload';
import { isMade, paint, readPhotos, storePhotos } from './inspect-photos-card';
import { openViewer, photoViewer } from './inspect-photos-draft';
import { lock, showError, showWindow } from './inspect-photos-window';
import { setStatus } from './parts-answer';

/** 지울지 묻는 창. 관리자 화면에만 있다. */
export const deleteBox = root?.querySelector<HTMLElement>('[data-pp-insp-del]') ?? null;

/** 지울지 묻고 있는 사진. */
export let asked: { card: Element; at: number; id: string; busy?: boolean } | null = null;

function askDelete(box: HTMLElement, card: Element, at: number, id: string): void {
  asked = { card, at, id };
  // 묻는 동안 뒤에 있는 크게 보기를 누르지 못하게 한다.
  (photoViewer()?.box() as HTMLElement).inert = true;
  showWindow(box, true);
}

export function openPhotos(card: Element, at: number, opener: HTMLElement | null): void {
  const data = readPhotos(card);
  const photos = data?.photos ?? [];
  if (!data || !photos.length) return;
  const box = data.admin && isMade(card, data) ? deleteBox : null;
  openViewer(card, photos, at, opener, box && ((index) => askDelete(box, card, index, photos[index]?.id ?? '')));
}

export function closeDelete(): void {
  if (!deleteBox || !asked || asked.busy) return;
  asked = null;
  showWindow(deleteBox, false);
  const viewer = photoViewer()?.box();
  if (!viewer) return;
  viewer.inert = false;
  viewer.querySelector<HTMLElement>('.insp-v__del')?.focus();
}

/** 지운 뒤 남은 사진이 있으면 그 자리에서 이어 본다. */
export async function removePhoto(): Promise<void> {
  const now = asked;
  if (!deleteBox || !now || now.busy) return;
  now.busy = true;
  lock(deleteBox, true);
  const failed = await inspectUpload().erase(now.id).then(() => null, (error: Error) => error);
  now.busy = false;
  lock(deleteBox, false);
  if (failed) {
    showError(deleteBox, failed.message);
    return;
  }
  const left = (readPhotos(now.card)?.photos ?? []).filter((photo) => photo.id !== now.id);
  closeDelete();
  photoViewer()?.close(true);
  storePhotos(now.card, left);
  paint();
  setStatus('검수 사진을 지웠습니다', false);
  if (left.length) openPhotos(now.card, Math.min(now.at, left.length - 1), now.card.querySelector<HTMLElement>('[data-pp-insp-see]'));
}
