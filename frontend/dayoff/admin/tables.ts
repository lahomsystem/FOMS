/** 컴퓨터의 휴무 신청 표: 머리 단추로 여는 작은 창과 출고 설정의 시공자 칸. */
import type { Html } from '../../shell/html';
import { html, NOTHING } from '../../shell/html';
import type { DayoffRequest, RequestBook } from './data';
import { isWaiting } from './data';
import { askedLine, badge, datesWithWeekday, daysOff, fullClashes, shortClashes, shortSum, totalDays } from './words';

const RULES = '*최소 7일전에 휴무신청을 해주셔야 합니다. *월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다.';

function decision(request: DayoffRequest): Html {
  if (!isWaiting(request)) return badge(request);
  const reject = html`<button type="button" class="fdo-sb fdo-sb--no" data-fdo-reject="${request.id}">안 됨</button>`;
  const approve = html`<button type="button" class="fdo-sb fdo-sb--ok" data-fdo-approve="${request.id}">받아 주기</button>`;
  return html`${reject} ${approve}`;
}

function rows(requests: DayoffRequest[], row: (request: DayoffRequest) => Html, columns: number, whenEmpty: string): Html[] {
  return requests.length ? requests.map(row) : [html`<tr><td colspan="${columns}" class="fdo-small">${whenEmpty}</td></tr>`];
}

function popRow(request: DayoffRequest): Html {
  const clashes = fullClashes(request);
  return html`
    <tr data-fdo-req="${request.id}">
      <td><b>${request.worker_name}</b><div class="fdo-small">${askedLine(request)}</div></td>
      <td>${datesWithWeekday(request)}${clashes ? html`<div class="fdo-clashs">${clashes}</div>` : NOTHING}</td>
      <td>${totalDays(daysOff(request))}</td>
      <td class="fdo-nw">${decision(request)}</td>
    </tr>`;
}

export function popTable({ waiting }: RequestBook, settingsUrl: string): Html {
  return html`
    <div class="fdo-h">🌙 휴무 신청 · 기다리는 ${waiting.length}건 <button type="button" class="fdo-x" data-fdo-pop-close aria-label="닫기">✕</button></div>
    <table class="fdo-rq">
      <tr><th>기사님</th><th>쉬려는 날</th><th class="fdo-nw">이번 달</th><th></th></tr>
      ${rows(waiting, popRow, 4, '기다리는 신청이 없습니다.')}
    </table>
    <a class="fdo-pop-foot" href="${settingsUrl}">지난 신청 · 기사님별 달력은 출고 설정 › 시공자 ›</a>`;
}

/** 기다리는 신청은 이번 달 휴무와 겹친 시공을, 지난 신청은 신청한 날과 까닭을 보인다. */
function lastCells(request: DayoffRequest): Html {
  if (!isWaiting(request)) {
    return html`<td class="fdo-small">${askedLine(request)}</td><td>${request.reject_reason}</td>`;
  }
  const clashes = shortClashes(request);
  return html`<td>${shortSum(daysOff(request))}</td>${clashes ? html`<td class="fdo-clashs">${clashes}</td>` : html`<td>없음</td>`}`;
}

function settingsRow(request: DayoffRequest): Html {
  return html`
    <tr data-fdo-req="${request.id}">
      <td><b>${request.worker_name}</b></td>
      <td>${datesWithWeekday(request)}</td>
      <td>${request.memo || '—'}</td>
      ${lastCells(request)}
      <td class="fdo-nw">${decision(request)}</td>
    </tr>`;
}

function pastTable(past: DayoffRequest[]): Html {
  return html`
    <table class="fdo-rq">
      <tr><th>기사님</th><th>쉬려는 날</th><th>하실 말씀</th><th>신청</th><th>까닭</th><th>지난 신청</th></tr>
      ${rows(past, settingsRow, 6, '지난 신청이 없습니다.')}
    </table>`;
}

export function settingsCard({ waiting, past }: RequestBook): Html {
  return html`
    <div class="fdo-set-card">
      <div class="fdo-h">🌙 휴무 신청 <span class="fdo-badge fdo-b-wait">기다림 ${waiting.length}</span>
        <button type="button" class="fdo-link" data-fdo-past>지난 신청 보기 ›</button>
      </div>
      <div class="fdo-ruleline">기사님 화면 안내: ${RULES}</div>
      <table class="fdo-rq">
        <tr><th>기사님</th><th>쉬려는 날</th><th>하실 말씀</th><th>이번 달 휴무</th><th>그날 잡힌 시공</th><th></th></tr>
        ${rows(waiting, settingsRow, 6, '기다리는 신청이 없습니다.')}
      </table>
      ${past ? pastTable(past) : NOTHING}
      <div class="fdo-set-gap"></div>
    </div>`;
}
