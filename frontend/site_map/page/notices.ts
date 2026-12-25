/** 불러오는 중 · 오류 · 잘린 건수 안내를 보여 준다. */
import { html, setHtml } from '../../shell/html';

/** 거르기 결과를 세어 둔 것 가운데 안내에 쓰는 값. */
export interface MapSummary {
  limit_truncated?: boolean;
  availability_unknown_excluded?: number;
}

/** 화면에 늘 있는 칸. */
export function part<T extends HTMLElement = HTMLElement>(id: string): T {
  return document.getElementById(id) as T;
}

/** 주문이 너무 많아 일부만 받았으면 알린다. */
export function updateTruncateNotice(summary: MapSummary | null | undefined): void {
  const banner = document.getElementById('map-truncate-banner');
  if (!banner) return;
  banner.style.display = summary?.limit_truncated ? 'block' : 'none';
}

/** 가능시간으로 거를 때, 가능시간을 적지 않아 빠진 주문이 몇 건인지 알린다. */
export function updateAvailUnknownNote(summary: MapSummary | null | undefined): void {
  const note = document.getElementById('as-avail-unknown-note');
  if (!note) return;
  const count = Number(summary?.availability_unknown_excluded || 0);
  if (count > 0) {
    note.textContent = `가능시간 미기입 ${count}건 제외`;
    note.style.display = '';
  } else {
    note.style.display = 'none';
  }
}

export function showLoading(): void {
  part('loading-overlay').style.display = 'flex';
  part('map-content').style.display = 'none';
}

export function hideLoading(): void {
  part('loading-overlay').style.display = 'none';
  part('map-content').style.display = 'block';
}

export function showError(message: string): void {
  hideLoading();
  setHtml(part('map-content'), html`
    <div class="error-message">
      <i class="fas fa-exclamation-triangle"></i>
      <h5>오류 발생</h5>
      <p>${message}</p>
      <button class="btn btn-primary" data-map-action="reload">다시 시도</button>
    </div>`);
}
