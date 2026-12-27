/** 서랍의 '내 일정': 시공일이 빠른 순으로 고객마다 한 줄. 줄을 누르면 단계별 날짜와 처리 단추가 펼쳐진다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { confirmOf } from '../lib/board';
import { orderAddress } from '../lib/links';
import { dateBox, lateBox, NO_VISIT_DAY, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { buildKey, buildTable, placeText } from '../lib/row';
import { dayAndLeft, kindWord, sentHow } from '../lib/text';
import { nowText, track } from '../lib/track';
import type { Build, MyTasks, ScheduleKind, ScheduleRow, Tag, UndatedRow } from '../lib/types';
import { dotted, item, who } from './item';
import { confirmTools, orderLink } from './todo';

/** 휴대폰 홈 달력에서 쓰는 그림과 같다(망치 · 줄자 · 렌치). */
const MARKS: Record<ScheduleKind, string> = {
  construction: 'mytask-mark--construction', measurement: 'mytask-mark--measurement', as: 'mytask-mark--as',
};

function chips(tags: readonly Tag[]): Html {
  return tags.length ? html`<span class="mytask-chips">${tags.map(tagChip)}</span>` : NOTHING;
}

function buildBody(row: Build, today: string): Html {
  const confirm = confirmOf(row.id);
  const tools = confirm && confirmTools(confirm);
  const measured = html`<button type="button" class="dwrd-ab dwrd-ab--ok" data-mytask-act="measured" data-mytask-id="${row.id}">실측 완료</button>`;
  const how = confirm && sentHow(confirm);
  return html`${placeText(row)}${track(row, today)}
    <div class="mytask-now"><p class="mytask-fact">${nowText(row)}${how ? html`<br>${how}` : NOTHING}</p>${tools?.picture ?? NOTHING}</div>
    <div class="mytask-desk-acts">${orderLink(row.id)}${tools?.buttons ?? NOTHING}${row.can_measure ? measured : NOTHING}${
      row.can_set ? dateBox(row, today) : NOTHING}</div>`;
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

/** 실측과 AS 는 따로 묶는다. AS 묶음 끝에는 방문일 미정이 온다. */
function visitSection(kind: ScheduleKind, { today, schedule, undated }: MyTasks): Html {
  const rows = [
    ...schedule.filter((row) => row.kind === kind).map((row) => visitRow(row, today)),
    ...undated.filter((row) => row.kind === kind).map(undatedRow),
  ];
  return section(`${kindWord(kind)} ${rows.length}`, rows);
}

function buildSection(head: string, builds: readonly Build[], today: string, opened: ReadonlySet<string>): Html {
  const rows = builds.map((build) => {
    const key = buildKey(build);
    return { build, isOpen: opened.has(key), toggle: html`data-mytask-fold="${key}"`, body: () => buildBody(build, today) };
  });
  return rows.length ? section(head, [buildTable(rows, today)]) : NOTHING;
}

export function scheduleBody(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, counts, unowned, builds, unbuilt, overdue, unpaid_after: unpaid, unplanned } = data;
  const late = counts.risky ? ` · 늦음 ${counts.risky}` : '';
  const folds = html`${lateBox(overdue, opened, 'desk')}${unpaidBox(unpaid, opened, 'desk')}${unplannedBox(unplanned, opened, 'desk')}`;
  const all = html`${unownedBox(unowned, today, opened, 'desk')}
    ${buildSection(`시공 ${builds.length} · 시공일 빠른 순${late}`, builds, today, opened)}
    ${buildSection(`시공일 미정 ${unbuilt.length}`, unbuilt, today, opened)}
    ${visitSection('measurement', data)}
    ${visitSection('as', data)}
    ${folds.text ? html`<div class="mytask-folds">${folds}</div>` : NOTHING}`;
  return all.text.trim() ? all : html`<div class="dwrd-empty">잡힌 일정이 없습니다.</div>`;
}
