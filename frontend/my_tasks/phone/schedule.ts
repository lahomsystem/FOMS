/** 내 일정 탭: 시공일이 지난 주문, 날짜별 시공 · 실측 · AS, 끝에 날짜 미정. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderAddress } from '../lib/links';
import { dateBox, orderNo, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { dayLeft, dayText, kindWord } from '../lib/text';
import type { MyTasks, ScheduleKind, ScheduleRow, Tag, UndatedRow } from '../lib/types';
import { callLink, section } from './row';

/** 홈 달력에서 쓰는 그림과 같다(망치 · 줄자 · 렌치). */
const MARKS: Record<ScheduleKind, string> = {
  construction: 'foms-tower__mark--construction',
  measurement: 'foms-tower__mark--measure',
  as: 'foms-tower__mark--as',
};

interface Texts {
  sub: string;
  /** 첫 딱지는 이름 줄 끝에, 둘째 딱지는 그 아랫줄 끝에 붙는다. */
  tags?: readonly Tag[];
  /** 왼쪽 종류 아래에 적는 글. */
  under?: string;
}

function main({ id, kind, name }: ScheduleRow | UndatedRow, { sub, tags = [], under = '' }: Texts): Html {
  return html`<a class="foms-tower__field-main" href="${orderAddress(id, 'phone')}">
    <span class="foms-tower__field-time"><i class="foms-tower__mark ${MARKS[kind]}" aria-hidden="true"></i>${kindWord(kind)}${under ? html`<small>${under}</small>` : NOTHING}</span>
    <span class="foms-tower__field-body">
      <span class="foms-tower__field-line"><span class="foms-tower__field-name">${name} ${orderNo(id)}</span>${tagChip(tags[0])}</span>
      <span class="foms-tower__field-line"><span class="foms-tower__field-addr">${sub}</span>${tagChip(tags[1])}</span>
    </span>
  </a>`;
}

function dotted(...texts: string[]): string {
  return texts.filter(Boolean).join(' · ');
}

function lateRow(row: ScheduleRow, today: string): Html {
  const texts = { sub: dotted(dayText(row.date), row.item), tags: row.tags, under: dayLeft(row.date, today) };
  return html`<div class="foms-tower__field foms-tower__field--risk mytask-plan is-late" data-mytask-key="late:${row.id}">
    ${main(row, texts)}${callLink(row.name, row.phone)}
  </div>`;
}

function dayRow(row: ScheduleRow): Html {
  return html`<div class="foms-tower__field mytask-plan" data-mytask-key="${row.kind}:${row.id}">
    ${main(row, { sub: dotted(row.item, row.address), tags: row.tags })}${callLink(row.name, row.phone)}
  </div>`;
}

function undatedRow(row: UndatedRow, today: string): Html {
  return html`<div class="foms-tower__field mytask-plan mytask-undated" data-mytask-key="${row.kind}:${row.id}">
    ${main(row, { sub: row.item })}${dateBox(row, today)}
  </div>`;
}

export function scheduleList(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, overdue, unpaid_after: unpaid, schedule, undated, unplanned, unowned } = data;
  if (![overdue, unpaid, schedule, undated, unplanned, unowned].some((rows) => rows.length)) {
    return html`<div class="foms-tower__empty">잡힌 일정이 없습니다.</div>`;
  }
  const days = [...new Set(schedule.map(({ date }) => date))].map((day) => {
    const isToday = day === today;
    const rows = schedule.filter(({ date }) => date === day).map(dayRow);
    return section(`${isToday ? '오늘 ' : ''}${dayText(day)}`, isToday ? '' : dayLeft(day, today), NOTHING, rows);
  });
  return html`${unownedBox(unowned, today, opened, 'phone')}
    ${overdue.length
    ? section(`시공일 지남 ${overdue.length}건`, '', NOTHING, overdue.map((row) => lateRow(row, today))) : NOTHING}
    ${unpaidBox(unpaid, opened, 'phone')}
    ${days}
    ${undated.length
      ? section(`날짜 미정 ${undated.length}건`, '', NOTHING, undated.map((row) => undatedRow(row, today))) : NOTHING}
    ${unplannedBox(unplanned, opened, 'phone')}`;
}
