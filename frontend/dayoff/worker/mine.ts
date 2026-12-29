/** 내 휴무 목록. 달마다 묶어 보여 주고, 기다리는 신청과 받은 휴무는 취소할 수 있다. */
import type { Html } from '../../shell/html';
import { html, NOTHING, setHtml } from '../../shell/html';
import type { DayoffBook, DayoffInfo, DayoffRequest } from './data';
import { cancelDayoff } from './cancel';
import { canCancel } from './data';
import { monthDay, weekdayName, yearMonth } from '../days';
import { closeLayers, layerBody, openLayer, showProblem } from './layers';

const BADGES = new Map([
  ['APPROVED', { name: 'fdo-b-ok', text: '받음' }],
  ['WAITING', { name: 'fdo-b-wait', text: '기다림' }],
  ['REJECTED', { name: 'fdo-b-no', text: '안 됨' }],
]);
const REMOVED = { name: 'fdo-b-cancel', text: '출고에서 취소' };

const FRAME = html`<div class="fdo-page" role="dialog" aria-modal="true" aria-label="내 휴무">
    <div class="fdo-hdr"><button type="button" class="fdo-ic" data-fdo-back aria-label="뒤로">‹</button>
      <span class="fdo-t">내 휴무</span><span class="fdo-ic"></span>
    </div>
    <div class="fdo-body" data-fdo-main><div class="fdo-empty">불러오는 중입니다.</div></div>
  </div>`;

/** 목록의 한 줄은 날짜 하나다. 출고 설정에서 바로 넣은 휴무는 신청이 없다. */
interface Entry {
  date: string;
  status: string;
  request: DayoffRequest | null;
}

function entriesOf(info: DayoffInfo): Entry[] {
  const asked = (info.requests ?? []).filter((request) => BADGES.has(request.status))
    .flatMap((request) => (request.dates ?? []).map((date): Entry => ({ date, status: request.status, request })));
  const approved = new Set(asked.filter((entry) => entry.status === 'APPROVED').map((entry) => entry.date));
  const added = (info.off_dates ?? []).filter((date) => !approved.has(date))
    .map((date): Entry => ({ date, status: 'APPROVED', request: null }));
  const shown = [...asked, ...added];
  return [...shown, ...removedEntries(info, new Set(shown.map((entry) => entry.date)))];
}

/** 출고에서 뺀 날. 그날의 마지막 신청(목록은 새것부터)이 출고에서 뺀 것일 때만 보인다. */
function removedEntries(info: DayoffInfo, shown: Set<string>): Entry[] {
  const latest = new Map<string, DayoffRequest>();
  for (const request of info.requests ?? []) {
    for (const date of request.dates ?? []) {
      if (!shown.has(date) && !latest.has(date)) latest.set(date, request);
    }
  }
  return [...latest].filter(([, request]) => request.canceled_by_shipment)
    .map(([date, request]): Entry => ({ date, status: request.status, request }));
}

function noteOf(request: DayoffRequest | null): string {
  if (!request) return '';
  if (request.status === 'REJECTED' && request.reject_reason) return `출고 담당: ${request.reject_reason}`;
  if (request.canceled_by_shipment) return `출고 담당이 ${(request.decided_at ?? '').slice(5, 10)}에 취소했습니다`;
  const askedOn = (request.created_at ?? '').slice(5, 10);
  return `${askedOn} 신청${request.memo ? ` · ${request.memo}` : ''}`;
}

function rowOf({ date, status, request }: Entry, info: DayoffInfo): Html {
  const badge = BADGES.get(status) ?? REMOVED;
  const note = noteOf(request);
  return html`<div class="fdo-row"><div class="fdo-dt">${monthDay(date)}(${weekdayName(date)})${note ? html`<small>${note}</small>` : NOTHING}</div>
    <span class="fdo-badge ${badge.name}">${badge.text}</span>
    ${canCancel(request, date, info) ? html`<button type="button" class="fdo-pill" data-fdo-cancel="${request?.id}">취소</button>` : NOTHING}
  </div>`;
}

function monthCard(month: string, entries: Entry[], info: DayoffInfo): Html {
  const rows = entries.filter((entry) => yearMonth(entry.date) === month).sort((a, b) => a.date.localeCompare(b.date));
  // 지난 달은 가까운 날부터 보여 준다.
  if (month < yearMonth(info.today ?? '')) rows.reverse();
  return html`<div class="fdo-sec">${Number(month.slice(5, 7))}월</div><div class="fdo-card fdo-card--rows">${rows.map((entry) => rowOf(entry, info))}</div>`;
}

function listOf(info: DayoffInfo): Html {
  const entries = entriesOf(info);
  if (!entries.length) return html`<div class="fdo-empty">아직 신청한 휴무가 없습니다.</div>`;
  const months = [...new Set(entries.map((entry) => yearMonth(entry.date)))].sort().reverse();
  return html`${months.map((month) => monthCard(month, entries, info))}`;
}

export class MyDayoffs {
  constructor(private readonly book: DayoffBook, private readonly openSheet: () => void) {}

  async open(): Promise<void> {
    openLayer('mine', FRAME);
    await this.book.load();
    this.draw();
  }

  press(target: Element): void {
    if (!target.closest('[data-fdo-layer="mine"]')) return;
    const cancel = target.closest<HTMLButtonElement>('[data-fdo-cancel]');
    if (cancel) void this.cancel(cancel);
    else if (target.closest('[data-fdo-new]')) this.openSheet();
    else if (target.closest('[data-fdo-back]')) closeLayers();
  }

  private draw(): void {
    const body = layerBody('mine');
    if (!body) return;
    const { info, problem } = this.book;
    if (info) setHtml(body, html`${listOf(info)}<button type="button" class="fdo-btn fdo-btn--mt" data-fdo-new>＋ 휴무 신청하기</button>`);
    else showProblem(body, problem);
  }

  private async cancel(button: HTMLButtonElement): Promise<void> {
    const id = button.getAttribute('data-fdo-cancel');
    // 그새 사라진 신청도 보낸다. 서버가 안 되는 까닭을 알려 준다.
    const request = this.book.info?.requests?.find((one) => String(one.id) === id) ?? { id: Number(id), status: 'WAITING' };
    if (await cancelDayoff(this.book, request, button)) this.draw();
  }
}
