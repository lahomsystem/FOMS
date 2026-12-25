/** 영업 택배를 태울 수 있는 실측 일정을 줄마다 그린다. */
import { html, NOTHING, type Html } from '../shell/html';

import type { Candidate } from './candidates';

const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

/** 월-일과 요일. 날짜 꼴이 아니면 적힌 글 그대로 보여 준다. */
function dateParts(value: string | undefined): { day: string; weekday: string } {
  const text = (value || '').slice(0, 10);
  const [, year, month, day] = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text) ?? [];
  if (!year) return { day: text, weekday: '' };
  const date = new Date(Number(year), Number(month) - 1, Number(day));
  return { day: `${month}-${day}`, weekday: WEEKDAYS[date.getDay()] ?? '' };
}

/** 차로 가는 거리를 알면 그 거리를, 모르면 곧은 거리를 '약'을 붙여 보여 준다. */
function distanceText(item: Candidate): string {
  if (item.distance_km != null) return `${item.distance_km}km`;
  return item.dist_km != null ? `약 ${item.dist_km}km` : '';
}

const durationText = (item: Candidate): string =>
  item.duration_min != null ? `차량 ${item.duration_min}분` : item.score_text || '';

const optional = (className: string, text: string | undefined): Html =>
  text ? html`<span class="${className}">${text}</span>` : NOTHING;

export function candidateRow(item: Candidate, index: number): Html {
  const { day, weekday } = dateParts(item.date);
  return html`<div class="erp-as-sd-cand${index === 0 ? ' erp-as-sd-cand--top' : ''}">
    <div class="erp-as-sd-cand__main">
      <div class="erp-as-sd-cand__date">
        <span class="erp-as-sd-cand__date-md">${day}</span>
        <span class="erp-as-sd-cand__date-dow">${weekday}</span>
      </div>
      <div class="erp-as-sd-cand__body">
        <div class="erp-as-sd-cand__line">
          ${optional('erp-as-sd-cand__manager', item.manager)}
          <span class="erp-as-sd-cand__who">#${item.id} ${item.customer_name}</span>
          ${optional('erp-as-sd-cand__time', item.time)}
        </div>
        <span class="erp-as-sd-cand__addr">${item.address}</span>
      </div>
      <div class="erp-as-sd-cand__dist">
        <span>${distanceText(item)}</span>
        <span class="erp-as-sd-cand__dist-sub">${durationText(item)}</span>
      </div>
    </div>
    <div class="erp-as-sd-cand__foot">
      <span class="erp-as-sd-cand__note">${item.type || '실측'} 일정</span>
      <span class="erp-as-sd-cand__msg js-as-sd-cand-msg" role="status"></span>
      <button type="button" class="erp-as-sd-cand__pick js-as-sd-pick" data-ref-order-id="${item.id}">이 일정에 태우기</button>
    </div>
  </div>`;
}
