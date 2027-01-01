/** 수정 요청에 붙일 사진. 고르는 즉시 한 장씩 줄여 올리고, 다시 고르면 바꿔 넣는다. */

import { shrink } from '../lib/shrink';
import { SLOW, post } from './request-wait';
import { type PartRequestDraft, type Photo, drawPhotos, opened, setBusy, showError } from './request-window';

/** 올리지 못했으면 `file` 이 없다. */
interface Uploaded {
  file?: { key: string; filename: string };
  bad?: Photo['bad'];
}

const MAX_PHOTOS = 3;
const WAIT_MS = 60_000;

/** 못 올린 까닭이 여럿이면 앞엣것을 알린다. */
const REASONS = [
  ['big', '사진이 너무 커요. 크기를 줄여 올려 주세요.'],
  ['slow', SLOW],
  ['bad', '사진을 다시 올려 주세요.'],
] as const;

async function upload({ orderId }: PartRequestDraft, original: File): Promise<Uploaded> {
  try {
    const file = await shrink(original);
    const form = new FormData();
    form.append('file', file, file.name);
    const url = `/api/orders/${encodeURIComponent(String(orderId))}/production/drawing-request/photo`;
    const { status, answer, slow } = await post<Uploaded>(url, { body: form }, WAIT_MS);
    if (slow) return { bad: 'slow' };
    // 서버 앞에서 막힌 큰 사진은 답이 JSON 이 아닐 수 있다.
    if (status === 413) return { bad: 'big' };
    return answer?.success === true ? { file: answer.data?.file } : {};
  } catch (error) {
    console.warn('[drawing-request] photo', error);
    return {};
  }
}

/** 못 올린 사진은 다 끝난 뒤에 한꺼번에 뺀다. */
function dropBad(request: PartRequestDraft): void {
  const why = REASONS.find(([reason]) => request.photos.some(({ bad }) => bad === reason));
  if (request.uploading || !why) return;
  request.photos = request.photos.filter(({ bad }) => !bad);
  showError(why[1]);
}

async function uploadAt(request: PartRequestDraft, file: File, index: number): Promise<void> {
  const saved = await upload(request, file);
  if (opened !== request) return;
  request.uploading -= 1;
  const photo = request.photos[index] as Photo;
  if (saved.file) {
    photo.key = saved.file.key;
    photo.filename = saved.file.filename;
  } else {
    photo.bad = saved.bad ?? 'bad';
  }
  dropBad(request);
  drawPhotos(request);
  setBusy(request, false);
}

export function takePhotos(files: File[]): void {
  if (!files.length || !opened) return;
  if (files.length > MAX_PHOTOS) {
    showError('사진은 3장까지 올릴 수 있어요.');
    return;
  }
  showError('');
  const request = opened;
  request.photos = files.map((file) => ({ key: '', filename: file.name, url: URL.createObjectURL(file) }));
  request.uploading = files.length;
  drawPhotos(request);
  setBusy(request, false);
  files.forEach((file, index) => { void uploadAt(request, file, index); });
}
