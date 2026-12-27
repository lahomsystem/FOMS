/** 사진을 올리는 동안 창에 미리 보여 주는 카드. */
import { html } from '../shell/html';

import type { FileDone } from './outside';

/** 올리는 파일마다 만든 카드의 id. */
export type UploadCards = Map<File, string>;

function previewUrl(file: File): string {
  try {
    return URL.createObjectURL(file);
  } catch (error) {
    console.warn('AS 첨부 미리보기 URL 생성 실패', error);
    return '';
  }
}

function waitingCard(file: File, id: string): string {
  const url = previewUrl(file);
  const preview = url
    ? html`<img src="${url}" class="rounded mb-2" style="width:100%;height:100px;object-fit:cover;filter:grayscale(80%);">`
    : html`<div class="w-100 rounded mb-2 d-flex align-items-center justify-content-center bg-white border" style="height:100px; color:#6c757d; font-size:0.8rem;">미리보기 없음</div>`;
  return html`<div id="${id}" class="col-md-4 col-sm-6 col-12 opacity-75">
    <div class="card h-100 bg-light border-dashed">
      <div class="card-body p-2 d-flex flex-column align-items-center justify-content-center position-relative" style="height: 180px;">
        ${preview}
        <div class="spinner-border text-primary position-absolute" style="top:50%;left:50%;margin-top:-1rem;margin-left:-1rem;" role="status"></div>
        <div class="small text-truncate w-100 text-center" title="${file.name}">${file.name}</div>
        <div class="small text-primary fw-bold mt-1 opt-pct">0%</div>
      </div>
    </div>
  </div>`.text;
}

/** 고른 파일마다 카드를 맨 앞에 넣는다. '없습니다' 안내가 있으면 치운다. */
export function addWaitingCards(gallery: Element | null, files: File[]): UploadCards {
  const cards: UploadCards = new Map();
  if (!gallery) return cards;
  const note = gallery.querySelector('.text-muted');
  if (note?.textContent?.includes('없습니다')) note.closest('.col-12')?.remove();
  files.forEach((file, index) => {
    const id = `opt-ul-as-${Date.now()}-${index}`;
    cards.set(file, id);
    gallery.insertAdjacentHTML('afterbegin', waitingCard(file, id));
  });
  return cards;
}

/** 한 장이 끝나면 그 카드에 '완료'나 '실패'를 적는다. */
export function markDone(cards: UploadCards, { entry, result }: FileDone): void {
  const card = document.getElementById(cards.get(entry.originalFile) ?? '');
  if (!card) return;
  const done = Boolean(result?.success);
  card.classList.remove('opacity-75');
  card.querySelector('.spinner-border')?.remove();
  const state = card.querySelector('.opt-pct');
  if (state) {
    state.textContent = done ? '완료' : '실패';
    state.classList.toggle('text-primary', done);
    state.classList.toggle('text-danger', !done);
  }
  card.querySelector('.card')?.classList.toggle('border-danger', !done);
  if (!done && result?.message) card.title = result.message;
}
