/** 서랍의 '내 일정': 시공일이 지난 주문, 날짜별 시공 · 실측 · AS, 날짜 미정. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderAddress } from '../lib/links';
import { dateBox, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { dayAndLeft, dayText, kindWord } from '../lib/text';
import type { MyTasks, ScheduleKind, ScheduleRow, Tag, UndatedRow } from '../lib/types';
import { dotted, item, who } from './item';

/** 휴대폰 홈 달력에서 쓰는 그림과 같다(망치 · 줄자 · 렌치). */
const MARKS: Record<ScheduleKind, string> = {
  construction: 'mytask-mark--construction', measurement: 'mytask-mark--measurement', as: 'mytask-mark--as',
};

function title({ kind, id, name }: ScheduleRow | UndatedRow): Html {
  const link = html`<a class="mytask-go" href="${orderAddress(id, 'desk')}">${who(id, name)}</a>`;
  return html`<i class="mytask-mark ${MARKS[kind]}" aria-hidden="true"></i> ${kindWord(kind)} ${link}`;
}

function chips(tags: readonly Tag[]): Html {
  return tags.length ? html`<span class="mytask-chips">${tags.map((tag) => tagChip(tag))}</span>` : NOTHING;
}

function lateRow(row: ScheduleRow, today: string): Html {
  const over = html`<span class="mytask-over">${dayAndLeft(row.date, today)}</span>`;
  return item({ title: title(row), badge: chips(row.tags), line: dotted(over, row.item) });
}

function datedRow(row: ScheduleRow): Html {
  return item({ title: title(row), badge: chips(row.tags), line: dotted(row.item, row.address) });
}

function undatedRow(row: UndatedRow, today: string): Html {
  return item({ title: title(row), badge: dateBox(row, today), line: dotted(row.item) });
}

function dayHead(text: string, isLate = false): Html {
  return html`<div class="dwrd-sec mytask-day${isLate ? ' dwrd-sec--late' : ''}">${text}</div>`;
}

/** 서버가 날짜 차례로 주므로 날짜가 바뀌는 곳에만 머리 줄을 넣는다. */
function days(rows: readonly ScheduleRow[], today: string): Html[] {
  return rows.map((row, i) => {
    if (row.date === rows[i - 1]?.date) return datedRow(row);
    const head = row.date === today ? `오늘 ${dayText(row.date)}` : dayAndLeft(row.date, today);
    return html`${dayHead(head)}${datedRow(row)}`;
  });
}

export function scheduleBody(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, overdue, unpaid_after: unpaid, schedule, undated, unplanned, unowned } = data;
  if (![overdue, unpaid, schedule, undated, unplanned, unowned].some((rows) => rows.length)) {
    return html`<div class="dwrd-empty">잡힌 일정이 없습니다.</div>`;
  }
  return html`${unownedBox(unowned, today, opened, 'desk')}
    ${overdue.length ? dayHead(`시공일 지남 ${overdue.length}`, true) : NOTHING}
    ${overdue.map((row) => lateRow(row, today))}
    ${unpaidBox(unpaid, opened, 'desk')}
    ${days(schedule, today)}
    ${undated.length ? dayHead(`날짜 미정 ${undated.length}`) : NOTHING}
    ${undated.map((row) => undatedRow(row, today))}
    ${unplannedBox(unplanned, opened, 'desk')}`;
}
