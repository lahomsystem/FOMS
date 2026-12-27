/** 휴대폰의 휴무 신청 목록. 화면을 가득 덮는다. */
import type { Html } from '../../shell/html';
import { html, NOTHING } from '../../shell/html';
import type { DayoffRequest, RequestBook } from './data';
import { isWaiting } from './data';
import { askedLine, badge, clashLines, datesWithWeekday, daysOff, longSum } from './words';

export const PAGE = html`
  <div class="fdo-page" role="dialog" aria-modal="true" aria-label="휴무 신청">
    <div class="fdo-hdr">
      <button type="button" class="fdo-ic" data-fdo-admin-back aria-label="뒤로">‹</button>
      <span class="fdo-t">휴무 신청</span>
      <span class="fdo-ic"></span>
    </div>
    <div class="fdo-body" data-fdo-admin-main></div>
  </div>`;

function noteBelow(request: DayoffRequest): Html {
  if (isWaiting(request)) return html`<br>${longSum(daysOff(request))}`;
  const wasRejected = request.status === 'REJECTED' && request.reject_reason;
  return wasRejected ? html`<br>까닭: ${request.reject_reason}` : NOTHING;
}

function decision(request: DayoffRequest): Html {
  return html`${clashLines(request)}
    <div class="fdo-two">
      <button type="button" class="fdo-btn fdo-btn--no" data-fdo-reject="${request.id}">안 됨</button>
      <button type="button" class="fdo-btn" data-fdo-approve="${request.id}">받아 주기</button>
    </div>`;
}

function dateWords(request: DayoffRequest): Html {
  return html`${datesWithWeekday(request)}${request.dates?.length === 1 ? ' 하루' : ''}`;
}

function card(request: DayoffRequest): Html {
  return html`
    <div class="fdo-card fdo-req" data-fdo-req="${request.id}">
      <div class="fdo-rtop"><span class="fdo-nm">${request.worker_name}</span>${badge(request)}</div>
      <div class="fdo-dates">${dateWords(request)}</div>
      <div class="fdo-meta">${askedLine(request)}${noteBelow(request)}</div>
      ${isWaiting(request) ? decision(request) : NOTHING}
    </div>`;
}

function cards(requests: DayoffRequest[], whenEmpty: string): Html[] {
  return requests.length ? requests.map(card) : [html`<div class="fdo-empty">${whenEmpty}</div>`];
}

export function phoneList({ waiting, past }: RequestBook): Html {
  return html`${cards(waiting, '기다리는 신청이 없습니다.')}
    <button type="button" class="fdo-sec" data-fdo-past>지난 신청 보기 ›</button>
    ${past ? cards(past, '지난 신청이 없습니다.') : NOTHING}`;
}
