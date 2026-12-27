/** 검수 사진 올리기 창을 열고, 저장하고, 닫는다. */

import { modal } from '../lib/links';
import { inspectUpload } from './inspect-upload';
import type { Draft } from './inspect-upload-draft';
import { paint, storePhotos } from './inspect-photos-card';
import { beginDraft, draft, drawDraft, dropDraft, upBox } from './inspect-photos-draft';
import { setStatus } from './parts-answer';

/** 빈 글이면 숨긴다. */
export function showError(box: Element, text: string): void {
  const node = box.querySelector<HTMLElement>('[data-pp-insp-err]');
  if (!node) return;
  node.textContent = text;
  node.hidden = !text;
}

export function showWindow(box: HTMLElement, on: boolean): void {
  box.hidden = !on;
  box.classList.toggle('is-open', on);
  if (!on) return;
  showError(box, '');
  box.querySelector<HTMLElement>('[data-pp-insp-close]')?.focus();
}

export function lock(box: Element, on: boolean): void {
  for (const field of box.querySelectorAll<HTMLButtonElement | HTMLInputElement>('button, input')) field.disabled = on;
}

export function openUpload(card: HTMLElement): void {
  const dialog = modal();
  if (!upBox || !dialog) return;
  const item = upBox.querySelector('[data-pp-insp-item]') as Element;
  item.textContent = '';
  item.appendChild(dialog.listItem(card, '', 'need'));
  beginDraft(card, upBox.querySelector('[data-pp-insw]') as HTMLElement, { fin: false });
  showWindow(upBox, true);
}

export function closeUpload(): void {
  if (!upBox || !draft || draft.fin || draft.busy) return;
  const { card } = draft;
  showWindow(upBox, false);
  dropDraft();
  // 사진 줄을 다시 그렸으면 창을 연 단추는 없어졌으므로 지금 있는 단추를 찾는다.
  card.querySelector<HTMLElement>('[data-pp-insp-add]')?.focus();
}

/** 사진을 올리는 동안 창을 잠근다. 실패하면 까닭을 적고, 올라간 사진까지 반영해 다시 그린다. */
async function send(box: HTMLElement, now: Draft): Promise<void> {
  const save = box.querySelector('[data-pp-insp-save]') as Element;
  now.busy = true;
  showError(box, '');
  lock(box, true);
  save.textContent = '저장하는 중…';
  const failed = await inspectUpload().flush(now, storePhotos).then(() => null, (error: Error) => error);
  now.busy = false;
  lock(box, false);
  if (failed) {
    drawDraft();
    showError(box, failed.message);
    return;
  }
  paint();
  closeUpload();
  setStatus('검수 사진을 저장했습니다', false);
}

export function saveUpload(): void {
  if (upBox && draft && !draft.busy && inspectUpload().dirty(draft)) void send(upBox, draft);
}
