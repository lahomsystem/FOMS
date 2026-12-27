/** 찾은 일정을 줄마다 그리고, 어느 일정에 이어져 있는지 보여 준다. */
import { html, NOTHING, setHtml, type Html } from '../shell/html';

import type { Candidate } from './candidates';

const NO_RESULT = html`
  <div class="text-center py-5 text-muted">
    <i class="fas fa-calendar-times mb-2" style="font-size:2rem;"></i>
    <p>해당 기준으로 조회된 일정이 없습니다.</p>
  </div>`;

const TYPE_BADGES: Record<string, string> = { 상차: 'bg-warning text-dark', 시공: 'bg-success' };

function dayOf(value: string | undefined): Date | null {
  const [, year, month, day] = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value ?? '') ?? [];
  return year ? new Date(Number(year), Number(month) - 1, Number(day)) : null;
}

function dateText(value: string | undefined): string {
  const day = dayOf(value);
  return day ? `${Number(value?.slice(5, 7))}월 ${Number(value?.slice(8, 10))}일` : value || '';
}

function daysFromToday(day: Date): number {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((day.getTime() - today.getTime()) / 86400000);
}

/** 줄 세운 까닭을 보여 주는 딱지. */
function reasonBadge(item: Candidate, sort: string): Html {
  if (sort === 'distance' && item.dist_km != null) {
    return html`<span class="badge bg-info text-dark ms-1">직선 ${item.dist_km}km</span>`;
  }
  if (sort === 'combined') return html`<span class="badge bg-secondary ms-1">거리+날짜 최적</span>`;
  const day = sort === 'date' ? dayOf(item.date) : null;
  const days = day ? daysFromToday(day) : -1;
  return days >= 0 ? html`<span class="badge bg-info text-dark ms-1">D+${days}</span>` : NOTHING;
}

function mapButton(item: Candidate): Html {
  const lat = Number(item.lat);
  const lng = Number(item.lng);
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return html`<span></span>`;
  return html`<button type="button" class="btn btn-sm btn-outline-info schedule-map-btn"
    data-lat="${lat}" data-lng="${lng}"
    data-address="${item.address}" data-name="${item.customer_name}"
    data-score-text="${item.score_text || ''}"><i class="fas fa-map"></i> 지도</button>`;
}

const linkButton = (item: Candidate): Html => html`<button type="button"
  class="btn btn-sm btn-outline-primary js-as-schedule-link"
  data-ref-order-id="${item.id}" data-ref-date="${item.date}"><i class="fas fa-link"></i> 이 일정에 매칭</button>`;

const scoreBadge = (text: string): Html =>
  html`<span class="badge bg-light text-dark border ms-2"><i class="fas fa-car-side me-1"></i>${text}</span>`;

/** `${' '}` 는 줄을 나눠 써도 글자 사이의 틈이 옛 화면과 같게 남도록 넣은 빈칸이다. */
function resultRow(item: Candidate, sort: string, canLink: boolean): Html {
  return html`<a class="list-group-item list-group-item-action p-3" href="/edit/${item.id}?open=erp-order">
    <div class="d-flex w-100 justify-content-between align-items-center mb-2">
      <div>
        <span class="badge ${TYPE_BADGES[item.type ?? ''] ?? 'bg-secondary'} me-2">${item.type}</span>${' '}
        <span class="fw-bold">${dateText(item.date)}</span>${' '}
        <span class="mx-2 text-muted">|</span>${' '}
        <span class="fw-semibold">${item.customer_name}</span>${' '}
        ${reasonBadge(item, sort)}
      </div>
      <small class="text-muted">#${item.id}</small>
    </div>
    <p class="mb-1 text-dark">
      <i class="fas fa-map-marker-alt text-danger me-1"></i> ${item.address}${' '}
      ${item.score_text ? scoreBadge(item.score_text) : NOTHING}
    </p>
    <div class="d-flex justify-content-between align-items-end mt-1">
      <span class="as-schedule-result__btns">${mapButton(item)}${canLink ? linkButton(item) : NOTHING}</span>
      <small class="text-primary fw-bold"><i class="fas fa-external-link-alt"></i> 바로가기</small>
    </div>
    ${canLink ? html`<div class="as-schedule-link-msg text-danger small mt-1" role="alert"></div>` : NOTHING}
  </a>`;
}

const linkButtonsIn = (list: Element) => Array.from(list.querySelectorAll<HTMLButtonElement>('.js-as-schedule-link'));

/** 찾은 일정을 그린다. 줄은 서버가 세운 차례 그대로다. `linkedRefId` 는 이미 이어져 있는 주문이다. */
export function renderResults(items: Candidate[], sort: string, canLink: boolean, linkedRefId: string): void {
  const list = document.getElementById('scheduleSearchResults');
  if (!list) return;
  if (!items.length) {
    setHtml(list, NO_RESULT);
    return;
  }
  setHtml(list, html`${items.map((item) => resultRow(item, sort, canLink))}`);
  if (linkedRefId) {
    markScheduleLinkApplied(linkButtonsIn(list).find((button) => button.dataset.refOrderId === linkedRefId) ?? null);
  }
}

/** 이어진 일정의 단추만 '매칭됨'으로 바꾼다. 한 AS 는 한 일정에만 이어지므로 나머지는 '매칭 변경'이다. */
export function markScheduleLinkApplied(active: HTMLElement | null): void {
  const list = document.getElementById('scheduleSearchResults');
  if (!list) return;
  linkButtonsIn(list).forEach((button) => {
    const isActive = button === active;
    button.textContent = isActive ? '매칭됨' : '매칭 변경';
    button.disabled = false;
    button.classList.toggle('btn-outline-primary', !isActive);
    button.classList.toggle('btn-success', isActive);
    button.classList.toggle('js-as-schedule-unlink', isActive);
    if (isActive) button.title = '눌러서 매칭을 해제합니다';
    else button.removeAttribute('title');
  });
}
