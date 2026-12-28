/** 접수에 함께 보낼 사진과 동영상. */

import { uploadPhotos } from '../../shell/bridges/photos';
import { html, setHtml } from '../../shell/html';
import { find, nextNumber, type Picked, state } from './state';

function forget(picked: Picked): void {
  if (picked.url) URL.revokeObjectURL(picked.url);
}

export function clearPhotos(): void {
  state.files.forEach(forget);
  state.files = [];
  find('[data-remake-strip]')?.querySelectorAll('.fld-rm-photo').forEach((chip) => { chip.remove(); });
}

function chipOf({ id, url }: Picked): HTMLElement {
  const chip = document.createElement('div');
  chip.className = 'fld-rm-photo';
  chip.setAttribute('data-remake-photo', id);
  setHtml(chip, html`
    ${url ? html`<img src="${url}" alt="고른 사진">` : html`<i class="fas fa-video" aria-hidden="true"></i>`}
    <button type="button" class="fld-rm-photo__del" data-remake-act="photo-remove" aria-label="이 사진 빼기">×</button>`);
  return chip;
}

export function addPhotos(input: HTMLInputElement): void {
  const strip = find('[data-remake-strip]');
  const add = strip?.querySelector('.fld-rm-add') ?? null;
  for (const file of Array.from(input.files ?? [])) {
    const url = file.type.startsWith('image/') ? URL.createObjectURL(file) : '';
    const picked = { id: `rm${nextNumber()}`, file, url };
    state.files.push(picked);
    strip?.insertBefore(chipOf(picked), add);
  }
  input.value = '';
}

export function removePhoto(button: Element): void {
  const chip = button.closest('[data-remake-photo]');
  if (!chip) return;
  const id = chip.getAttribute('data-remake-photo');
  state.files.filter((picked) => picked.id === id).forEach(forget);
  state.files = state.files.filter((picked) => picked.id !== id);
  chip.remove();
}

/** 고른 사진을 시공 첨부로 올리고, 올라간 첨부의 번호와 못 올린 장수를 돌려준다. */
export async function sendPhotos(orderId: string): Promise<{ ids: unknown[]; failed: number }> {
  if (!state.files.length) return { ids: [], failed: 0 };
  const sent = await uploadPhotos({
    orderId,
    files: state.files.map((picked) => picked.file),
    folder: `orders/${orderId}/attachments`,
    category: 'construction',
    sortOrders: state.files.map((_, index) => index),
    useDirectUpload: true,
  }).catch(() => null);
  const ids = (sent?.results ?? [])
    .filter((result) => result?.success)
    .map((result) => (result?.attachment as { id?: unknown } | undefined)?.id)
    .filter((id) => id != null);
  return { ids, failed: state.files.length - ids.length };
}
