/** AS 처리 칸의 사진. 고른 사진은 보내기를 누를 때까지 화면에만 둔다. */
import { html, setHtml } from '../../shell/html';
import { uploadPhotos } from '../../shell/bridges/photos';
import type { UploadOptions, UploadResult } from '../../shell/bridges/photos';
import { kept } from '../lib/kept';
import { refresh, stateOf } from './as-form';
import type { Photo } from './as-form';

const numbers = kept('constructionHomeAsNumbers', { last: 0 });

/** 사진과 완료 열쇠에 붙이는 번호. 화면을 갈아 끼워도 이어서 매긴다. */
export function nextNumber(): number {
  numbers.last += 1;
  return numbers.last;
}

function addChip(form: Element, { id, isVideo, url }: Photo): void {
  const add = form.querySelector('[data-asdone-strip] .fld-asdone__add');
  const media = isVideo ? html`<i class="fas fa-video" aria-hidden="true"></i>` : html`<img src="${url}" alt="올릴 사진">`;
  const made = document.createElement('template');
  setHtml(made, html`
    <span class="fld-asdone__photo${isVideo ? ' fld-asdone__photo--video' : ''}" data-asdone-new="${id}">
      <span class="fld-asdone__thumb">${media}</span>
      <button type="button" class="fld-asdone__x" data-asdone-act="photo-remove" aria-label="사진 지우기">×</button>
    </span>`);
  add?.before(made.content);
}

export function addChosen(input: HTMLInputElement): void {
  const form = input.closest('[data-asdone-form]');
  if (!form) return;
  for (const file of Array.from(input.files ?? [])) {
    const isVideo = file.type.startsWith('video/');
    const photo = { id: nextNumber(), file, isVideo, url: isVideo ? '' : URL.createObjectURL(file) };
    stateOf(form).files.push(photo);
    addChip(form, photo);
  }
  input.value = '';
  refresh(form);
}

/** 이미 올라가 있던 사진은 저장할 때 지우려고 번호만 적어 둔다. */
export function removePhoto(button: Element): void {
  const chip = button.closest('.fld-asdone__photo');
  const form = button.closest('[data-asdone-form]');
  if (!chip || !form) return;
  const state = stateOf(form);
  const existing = chip.getAttribute('data-asdone-existing');
  if (existing) {
    state.removed.push(existing);
  } else {
    const id = Number(chip.getAttribute('data-asdone-new'));
    for (const photo of state.files) if (photo.id === id && photo.url) URL.revokeObjectURL(photo.url);
    state.files = state.files.filter((photo) => photo.id !== id);
  }
  chip.remove();
  refresh(form);
}

/** AS 기록에 딸린 사진을 올린다. 올리는 스크립트가 없거나 도중에 멈추면 null 이다. */
export async function sendAsPhotos(orderId: string, photos: readonly Photo[], where: Pick<UploadOptions, 'asLogId' | 'sortOrders'>): Promise<UploadResult | null> {
  try {
    return await uploadPhotos({
      orderId,
      files: photos.map((photo) => photo.file),
      folder: `orders/${orderId}/attachments`,
      category: 'as',
      ...where,
      useDirectUpload: true,
    });
  } catch (error) {
    console.warn('AS 사진을 올리다 멈췄습니다.', error);
    return null;
  }
}
