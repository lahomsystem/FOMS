/** 수정 요청에 붙일 사진. 고르는 즉시 한 장씩 줄여 올리고, 다시 고르면 바꿔 넣는다. */

import { ask } from '../../shell/hub';
import { type PartRequestDraft, type Photo, drawPhotos, opened, setBusy, showError } from './request-window';

type Shrink = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File>;

interface Answer {
  success?: boolean;
  data?: { file?: { key: string; filename: string } };
}

/** 올리지 못했으면 `file` 이 없다. */
interface Uploaded {
  file?: { key: string; filename: string };
  big?: boolean;
}

const MAX_PHOTOS = 3;

/** 주문 화면과 같은 공용 스크립트로 줄인다. 줄이지 못하면 원본을 올린다. */
async function shrink(file: File): Promise<File> {
  const compress = ask<Shrink>('compressImageFile');
  return compress ? compress(file, { quality: 0.8, pngToJpeg: true }).catch(() => file) : file;
}

async function upload({ orderId }: PartRequestDraft, original: File): Promise<Uploaded> {
  try {
    const file = await shrink(original);
    const form = new FormData();
    form.append('file', file, file.name);
    const url = `/api/orders/${encodeURIComponent(String(orderId))}/production/drawing-request/photo`;
    const response = await fetch(url, { method: 'POST', credentials: 'same-origin', body: form });
    // 서버 앞에서 막힌 큰 사진은 답이 JSON 이 아닐 수 있다.
    if (response.status === 413) return { big: true };
    const answer = await response.json().catch(() => null) as Answer | null;
    return answer?.success === true ? { file: answer.data?.file } : {};
  } catch (error) {
    console.warn('[drawing-request] photo', error);
    return {};
  }
}

/** 못 올린 사진은 다 끝난 뒤에 한꺼번에 뺀다. */
function dropBad(request: PartRequestDraft): void {
  const bad = request.photos.filter((photo) => photo.bad);
  if (request.uploading || !bad.length) return;
  request.photos = request.photos.filter((photo) => !photo.bad);
  showError(bad.some((photo) => photo.bad === 'big') ? '사진이 너무 커요. 크기를 줄여 올려 주세요.' : '사진을 다시 올려 주세요.');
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
    photo.bad = saved.big ? 'big' : 'bad';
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
