/** 서랍의 '내 일정': 시공일이 빠른 순으로 고객마다 한 줄. 진행 단계와 처리 단추가 줄 안에 있다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { confirmOf } from '../lib/board';
import { orderAddress } from '../lib/links';
import { dateBox, lateBox, NO_VISIT_DAY, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { dayAndLeft, kindWord, sentHow } from '../lib/text';
import { isLate, nowText, paceTag, track } from '../lib/track';
import type { Build, MyTasks, ScheduleKind, ScheduleRow, Tag, UndatedRow } from '../lib/types';
import { dotted, item, who } from './item';
import { confirmTools, orderLink } from './todo';

/** 휴대폰 홈 달력에서 쓰는 그림과 같다(망치 · 줄자 · 렌치). */
const MARKS: Record<ScheduleKind, string> = {
  construction: 'mytask-mark--construction', measurement: 'mytask-mark--measurement', as: 'mytask-mark--as',
};

function chips(tags: readonly (Tag | undefined)[]): Html {
  return tags.some(Boolean) ? html`<span class="mytask-chips">${tags.map(tagChip)}</span>` : NOTHING;
}

function buildActions(row: Build, today: string): Html {
  const confirm = confirmOf(row.id);
  const tools = confirm && confirmTools(confirm);
  const measured = html`<button type="button" class="dwrd-ab dwrd-ab--ok" data-mytask-act="measured" data-mytask-id="${row.id}">실측 완료</button>`;
  const how = confirm && sentHow(confirm);
  return html`${track(row, today)}
    <div class="mytask-now"><p class="mytask-fact">${nowText(row)}${how ? html`<br>${how}` : NOTHING}</p>${tools?.picture ?? NOTHING}</div>
    <div class="mytask-desk-acts">${orderLink(row.id)}${tools?.buttons ?? NOTHING}${row.can_measure ? measured : NOTHING}${
      row.can_set ? dateBox(row, today) : NOTHING}</div>`;
}

function buildRow(row: Build, today: string): Html {
  const { id, name, due, balance } = row;
  return html`<div class="mytask-build${isLate(row) ? ' is-late' : ''}">${item({
    title: who(id, name),
    badge: chips([paceTag(row, today), balance ? ['warn', `잔금 ${balance}`] : undefined]),
    line: dotted(html`<span class="dwrd-due">${due ? `시공 ${dayAndLeft(due, today)}` : '시공일 미정'}</span>`, row.item, row.address),
    actions: buildActions(row, today),
  })}</div>`;
}

function title({ kind, id, name }: ScheduleRow | UndatedRow): Html {
  const link = html`<a class="mytask-go" href="${orderAddress(id, 'desk')}">${who(id, name)}</a>`;
  return html`<i class="mytask-mark ${MARKS[kind]}" aria-hidden="true"></i> ${kindWord(kind)} ${link}`;
}

function visitRow(row: ScheduleRow, today: string): Html {
  const day = html`<span class="dwrd-due">${dayAndLeft(row.date, today)}</span>`;
  return item({ title: title(row), badge: chips(row.tags), line: dotted(day, row.item, row.address) });
}

function undatedRow(row: UndatedRow): Html {
  return item({ title: title(row), badge: NO_VISIT_DAY, line: dotted(row.item) });
}

function section(head: string, rows: readonly Html[]): Html {
  return rows.length ? html`<div class="dwrd-sec mytask-day">${head}</div>${rows}` : NOTHING;
}

export function scheduleBody(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, counts, unowned, builds, unbuilt, schedule, undated, overdue, unpaid_after: unpaid, unplanned } = data;
  const late = counts.risky ? ` · 늦음 ${counts.risky}` : '';
  const visits = [...schedule.map((row) => visitRow(row, today)), ...undated.map(undatedRow)];
  const folds = html`${lateBox(overdue, opened, 'desk')}${unpaidBox(unpaid, opened, 'desk')}${unplannedBox(unplanned, opened, 'desk')}`;
  const all = html`${unownedBox(unowned, today, opened, 'desk')}
    ${section(`시공 ${builds.length} · 시공일 빠른 순${late}`, builds.map((row) => buildRow(row, today)))}
    ${section(`시공일 미정 ${unbuilt.length}`, unbuilt.map((row) => buildRow(row, today)))}
    ${section(`실측 · AS ${visits.length}`, visits)}
    ${folds.text ? html`<div class="mytask-folds">${folds}</div>` : NOTHING}`;
  return all.text.trim() ? all : html`<div class="dwrd-empty">잡힌 일정이 없습니다.</div>`;
}
