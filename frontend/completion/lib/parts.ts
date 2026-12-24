/** 여러 묶음이 함께 쓰는 작은 조각: 배지 · 제목 줄 · 빈 목록 글 · 사진 단추. */
import { html, type Html } from '../../shell/html';
import type { Photo, PhotoKind } from './types';

export const AS_OPEN_CHIP = html`<span class="foms-cmp-chip is-alert">AS 접수</span>`;

export function photoCountChip(count = 0): Html {
  return count > 0
    ? html`<span class="foms-cmp-chip">사진 ${count}</span>`
    : html`<span class="foms-cmp-chip is-alert">사진 없음</span>`;
}

export function asDoneChip(photoCount: number): Html {
  return html`<span class="foms-cmp-chip">AS 끝 · 사진 ${photoCount}</span>`;
}

export function emptyNote(text: string): Html {
  return html`<p class="foms-cmp-empty">${text}</p>`;
}

/** 맨 위 제목은 'is-first', 앞 묶음과 떨어진 아래 제목은 'is-gap'. */
export type HeadSpacing = 'is-first' | 'is-gap' | '';

export function sectionHead(title: string, count: string, spacing: HeadSpacing): Html {
  return html`<div class="foms-section-header foms-cmp-sec-head${spacing && ` ${spacing}`}">
    <h2>${title}</h2>
    <span>${count}</span>
  </div>`;
}

export function isVideo(photo: Photo): boolean {
  return String(photo.file_type || '').toLowerCase().includes('video');
}

/** 작은 그림 한 칸의 안쪽. 동영상은 재생 표시만 둔다. */
export function thumbInner(photo: Photo): Html {
  if (isVideo(photo)) return html`<span class="foms-cmp-thumb__play" aria-hidden="true">&#9654;</span>`;
  return html`<img src="${photo.small_url || photo.view_url || '#'}" alt="" loading="lazy">`;
}

interface PhotoButton {
  orderId: number;
  kind: PhotoKind;
  /** 그 집 사진 묶음 전체에서의 차례. 누르면 이 차례의 사진이 열린다. */
  index: number;
  label: string;
  inner: Html;
}

export function photoButton({ orderId, kind, index, label, inner }: PhotoButton): Html {
  return html`<button type="button" class="foms-cmp-thumb"
    data-cmp-view="${orderId}" data-kind="${kind}" data-index="${index}" aria-label="${label}">${inner}</button>`;
}
