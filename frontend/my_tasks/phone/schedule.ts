/** 내 일정 탭: 시공일이 빠른 순으로 고객마다 한 줄. 진행 단계와 처리 단추가 줄 안에 있다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { confirmOf } from '../lib/board';
import { orderAddress, phoneAddress } from '../lib/links';
import { openRow } from '../lib/open-row';
import { dateBox, lateBox, NO_VISIT_DAY, orderNo, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { dayLeft, dayText, kindWord } from '../lib/text';
import { isLate, nowText, paceTag, track } from '../lib/track';
import type { Build, MyTasks, ScheduleKind, ScheduleRow, UndatedRow } from '../lib/types';
import { callLink, section } from './row';
import { confirmBody } from './todo';

/** 홈 달력에서 쓰는 그림과 같다(망치 · 줄자 · 렌치). */
const MARKS: Record<ScheduleKind, string> = {
  construction: 'foms-tower__mark--construction',
  measurement: 'foms-tower__mark--measure',
  as: 'foms-tower__mark--as',
};

function dotted(...texts: string[]): string {
  return texts.filter(Boolean).join(' · ');
}

/** 고객 컨펌을 기다리지 않는 줄의 단추: 실측 완료 · 고객 전화 · 주문 열기. */
function plainActions({ id, phone, can_measure: canMeasure }: Build): Html {
  const measured = html`<button type="button" class="foms-drawing-action-bar__btn foms-drawing-action-bar__btn--success"
    data-mytask-act="measured" data-mytask-id="${id}"><i class="fas fa-check" aria-hidden="true"></i><span>실측 완료</span></button>`;
  const call = html`<a class="foms-drawing-action-bar__btn" href="${phoneAddress(phone)}"><i class="fas fa-phone" aria-hidden="true"></i><span>고객 전화</span></a>`;
  return html`<div class="mytask-acts">${canMeasure ? measured : NOTHING}${phone ? call : NOTHING}</div>
    <a class="mytask-order" href="${orderAddress(id, 'phone')}">주문 열기 →</a>`;
}

function buildBody(row: Build): Html {
  const confirm = confirmOf(row.id);
  const now = nowText(row);
  return html`${now.text ? html`<p class="mytask-fact">${now}</p>` : NOTHING}
    ${row.balance ? html`<p class="mytask-fact"><b>잔금 ${row.balance}</b> · 아직 입금이 확인되지 않았습니다.</p>` : NOTHING}
    ${confirm ? html`<div class="mytask-gap">${confirmBody(confirm)}</div>` : plainActions(row)}`;
}

function buildRow(row: Build, today: string): Html {
  const { id, name, due, balance } = row;
  const key = `build:${id}`;
  const isOpen = openRow() === key;
  const state = `${isLate(row) ? ' foms-tower__field--risk is-late' : ''}${isOpen ? ' is-open' : ''}`;
  return html`<div class="foms-tower__field mytask-row mytask-build${state}" data-mytask-key="${key}">
    <button type="button" class="foms-tower__field-main" data-mytask-toggle aria-expanded="${String(isOpen)}">
      <span class="foms-tower__field-time">${due ? html`${dayLeft(due, today)}<small>${dayText(due)}</small>` : '미정'}</span>
      <span class="foms-tower__field-body">
        <span class="foms-tower__field-line"><span class="foms-tower__field-name">${name} ${orderNo(id)}</span>${tagChip(paceTag(row, today))}</span>
        <span class="foms-tower__field-line"><span class="foms-tower__field-addr">${dotted(row.item, row.address)}</span>${
          balance ? tagChip([row.soon ? 'risk' : 'warn', `잔금 ${balance}`]) : NOTHING}</span>
      </span>
      ${track(row, today)}
    </button>
    ${callLink(name, row.phone)}
    ${row.can_set ? html`<div class="mytask-setday">${dateBox(row, today)}</div>` : NOTHING}
    ${isOpen ? html`<div class="mytask-open">${buildBody(row)}</div>` : NOTHING}
  </div>`;
}

/** 실측 · AS 줄. 왼쪽에는 날짜를, 종류는 이름 앞에 적는다. */
function visitMain({ id, kind, name }: ScheduleRow | UndatedRow, left: Html, sub: string, chip: Html): Html {
  return html`<a class="foms-tower__field-main" href="${orderAddress(id, 'phone')}">
    <span class="foms-tower__field-time">${left}</span>
    <span class="foms-tower__field-body">
      <span class="foms-tower__field-line"><span class="foms-tower__field-name"><i class="foms-tower__mark ${MARKS[kind]}" aria-hidden="true"></i> ${kindWord(kind)} · ${name} ${orderNo(id)}</span>${chip}</span>
      <span class="foms-tower__field-line"><span class="foms-tower__field-addr">${sub}</span></span>
    </span>
  </a>`;
}

function visitRow(row: ScheduleRow, today: string): Html {
  const left = html`${dayLeft(row.date, today)}<small>${dayText(row.date)}</small>`;
  return html`<div class="foms-tower__field mytask-plan" data-mytask-key="${row.kind}:${row.id}">
    ${visitMain(row, left, dotted(row.item, row.address), tagChip(row.tags[0]))}${callLink(row.name, row.phone)}
  </div>`;
}

function undatedRow(row: UndatedRow): Html {
  return html`<div class="foms-tower__field mytask-plan mytask-undated" data-mytask-key="undated:${row.id}">
    ${visitMain(row, html`미정`, row.item, NOTHING)}${NO_VISIT_DAY}
  </div>`;
}

function visitSection({ today, schedule, undated }: MyTasks): Html {
  const rows = [...schedule.map((row) => visitRow(row, today)), ...undated.map(undatedRow)];
  return rows.length ? section(`실측 · AS ${rows.length}건`, '날짜 빠른 순', NOTHING, rows) : NOTHING;
}

function buildSection({ today, builds, counts }: MyTasks): Html {
  if (!builds.length) return NOTHING;
  const alert = counts.risky ? html`<b>늦음 ${counts.risky}건</b> — 시공일에 맞추려면 서둘러야 합니다` : NOTHING;
  return section(`시공 ${builds.length}건`, '시공일 빠른 순', alert, builds.map((row) => buildRow(row, today)));
}

export function scheduleList(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, unowned, unbuilt, overdue, unpaid_after: unpaid, unplanned } = data;
  const all = html`${unownedBox(unowned, today, opened, 'phone')}
    ${buildSection(data)}
    ${unbuilt.length ? section(`시공일 미정 ${unbuilt.length}건`, '', NOTHING, unbuilt.map((row) => buildRow(row, today))) : NOTHING}
    ${visitSection(data)}
    ${lateBox(overdue, opened, 'phone')}
    ${unpaidBox(unpaid, opened, 'phone')}
    ${unplannedBox(unplanned, opened, 'phone')}`;
  return all.text.trim() ? all : html`<div class="foms-tower__empty">잡힌 일정이 없습니다.</div>`;
}
