/** AS 도면을 시작한다. AS 접수가 없으면 접수도 함께 하고, 사진과 채널톡 접수를 잇는다. */
import { ask } from '../../shell/hub';
import { base, type Done, orderId, post, pushChannel, reloadSoon, setStatus } from './as-card';
import { askServer } from './server';

type Started = Extract<Done, { ok: true }>['data'];
type Shrink = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File>;

/** 주문 화면의 AS 사진과 같은 규칙으로 줄인다. 줄이는 스크립트가 없거나 줄이지 못하면 원본을 쓴다. */
async function shrink(photo: File): Promise<File> {
  try {
    return await ask<Shrink>('compressImageFile')?.(photo, { quality: 0.8, pngToJpeg: true }) ?? photo;
  } catch {
    return photo;
  }
}

/** 방금 만든 AS 접수 기록에 사진을 한 장씩 올리고, 못 올린 장수를 돌려준다. */
async function uploadPhotos(id: string, photos: File[], logId: number | string): Promise<number> {
  let failed = 0;
  for (const [index, photo] of photos.entries()) {
    const small = await shrink(photo);
    const form = new FormData();
    form.append('file', small, small.name);
    form.append('category', 'as');
    form.append('as_log_id', String(logId));
    form.append('sort_order', String(index));
    const { body } = await askServer(`/api/orders/${encodeURIComponent(id)}/attachments`, { method: 'POST', body: form });
    if (!body?.success) failed += 1;
  }
  return failed;
}

/** 고른 사진을 올린다. 못 올린 것이 있으면 뒤 안내에 덧붙일 글을 준다. 카드가 없는 화면으로 옮겼으면 null 이다. */
async function sendPhotos(form: Element, { registered_as, reception_log_id }: Started): Promise<string | null> {
  const photos = Array.from(form.querySelector<HTMLInputElement>('[data-dw-as-photos]')?.files ?? []);
  if (!registered_as || !photos.length || !reception_log_id) return '';
  setStatus('사진을 올리고 있어요…', true);
  const id = orderId();
  if (id === null) return null;
  const failed = await uploadPhotos(id, photos, reception_log_id);
  return failed ? ` 사진 ${failed}장을 못 올렸어요. 주문 화면 AS 칸에서 다시 올려 주세요.` : '';
}

/** 접수한 것을 채널톡에도 올리고 안내한다. 카드가 없는 화면으로 옮겼으면 아무것도 하지 않는다. */
async function tellChannel(photoNote: string): Promise<void> {
  const id = orderId();
  if (id === null) return;
  const pushed = await pushChannel(id);
  if (!pushed.ok) {
    setStatus(`AS 접수와 도면 시작은 됐어요. 채널톡 AS방 접수는 못 했어요: ${pushed.message} 카드의 [채널톡 AS방에 접수 올리기]로 다시 보내 주세요.${photoNote}`, false);
    reloadSoon(photoNote ? 6000 : 3500);
    return;
  }
  setStatus(`AS 접수, AS 도면 시작, 채널톡 AS방 접수를 했어요.${photoNote}`, !photoNote);
  reloadSoon(photoNote ? 4500 : 1200);
}

interface StartBody {
  memo: string;
  as_register?: { content: string };
}

/** 적은 것을 모은다. 꼭 써야 하는 AS 내용이 비었으면 알리고 null 을 준다. */
function readForm(form: Element): StartBody | null {
  const memo = form.querySelector<HTMLInputElement>('[data-dw-as-memo]')?.value.trim() ?? '';
  const field = form.querySelector<HTMLTextAreaElement>('[data-dw-as-content]');
  if (!field) return { memo };
  const content = field.value.trim();
  if (content) return { memo, as_register: { content } };
  setStatus('AS 내용을 적어 주세요.', false);
  field.focus();
  return null;
}

export async function start(form: Element, button: HTMLButtonElement): Promise<void> {
  const body = readForm(form);
  if (!body) return;
  button.disabled = true;
  setStatus('저장하고 있어요…', true);
  const saved = await post(`${base()}/drawing/as/start`, body);
  if (!saved.ok) {
    button.disabled = false;
    setStatus(saved.message, false);
    return;
  }
  const photoNote = await sendPhotos(form, saved.data);
  if (photoNote === null) return;
  if (saved.data.registered_as && form.querySelector<HTMLInputElement>('[data-dw-as-channel]')?.checked) {
    await tellChannel(photoNote);
    return;
  }
  setStatus(`AS 도면을 시작했어요. [AS 도면 그리기]로 마법사를 여세요.${photoNote}`, !photoNote);
  reloadSoon(photoNote ? 4500 : 1200);
}
