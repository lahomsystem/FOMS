/** 폰 화면: 탭 숫자, 이번 주 고리, 보는 사람마다 다른 목록. */
import { doneCountLabel, visitPhoneRow } from './as-visit';
import {
  asVisitCard, constructionChips, constructionDayRow, doneRow, numberedRow, salesAsCard, salesWeekCard, todayCard,
} from './cards';
import { dayWord } from '../shell/dates';
import { dayGroupsHtml, dayNavHtml } from './lib/day-nav';
import { html, NOTHING, setHtml, type Html } from '../shell/html';
import {
  asDoneThisWeek, doneOrders, doneThisWeekOrders, doneTodayOrders, finishedCount, finishedRows, openAsOrders, remakeOrders,
  repeatedOnConstructionDay, visitsOn, withVisits,
} from './lib/lists';
import { allPhotoCount, asText, asWorker, byDoneDayDesc, byDoneTime, doneDay, firstWorker, salesManagerText } from './lib/orders';
import { AS_OPEN_CHIP, asDoneChip, emptyNote, sectionHead } from './lib/parts';
import { ringHtml } from './lib/ring';
import { state } from './lib/state';
import { joinDots } from './lib/text';
import type { Order, Row } from './lib/types';
import { managerRemakeSection, remakeSection } from './remake';

const GREEN = '#3dd3ae';
const BLUE = '#6fa3ee';
const RED = '#ee6a86';

function drawTabs(root: HTMLElement): void {
  const counts: Record<string, number> = {
    today: doneTodayOrders().length,
    week: doneThisWeekOrders().length,
    as: openAsOrders().length,
    remake: remakeOrders().length,
    done: doneOrders().length,
  };
  root.querySelectorAll('[data-cmp-tabs] [data-tab]').forEach((button) => {
    const tab = button.getAttribute('data-tab') || '';
    const isActive = tab === state.tab;
    const count = button.querySelector('.foms-cmp-tab__num');
    if (count) count.textContent = String(counts[tab] || 0);
    button.classList.toggle('is-active', isActive);
    button.setAttribute('aria-pressed', String(isActive));
  });
}

function ringHeadline(isManager: boolean): string {
  const { total, done } = state.week;
  if (!total) return '이번 주 시공이 아직 없습니다';
  return isManager ? `시공 ${total}곳 가운데 ${done}곳이 완료됐습니다` : `이번 주 ${total}곳 가운데 ${done}곳이 끝났습니다`;
}

function drawRing(root: HTMLElement): void {
  const box = root.querySelector<HTMLElement>('[data-cmp-ring]');
  if (!box) return;
  if (state.view === 'sales') {
    box.hidden = true;
    return;
  }
  const { total, done, left, as, label } = state.week;
  const isManager = state.view === 'boss';
  const doneWord = isManager ? '완료' : '끝남';
  const waiting = { count: left, color: BLUE, label: '남음', dotClass: 'is-wait' };
  setHtml(box, ringHtml({
    total,
    done,
    parts: [
      { count: done, color: GREEN, label: doneWord },
      ...(isManager ? [waiting] : []),
      { count: as, color: RED, label: 'AS', dotClass: 'is-as' },
    ],
    centerLabel: doneWord,
    range: label,
    headline: ringHeadline(isManager),
  }));
}

function doneListRow(row: Row): Html {
  if (row.isVisit) return visitPhoneRow(row);
  return row.onConstructionDay ? constructionDayRow(row) : doneRow(row);
}

/** 끝난 것을 날짜별로. 오늘 카드가 위에 있으면 오늘 것은 빼서 겹치지 않게 한다. */
function doneSection(isBelowToday: boolean): Html {
  const rows = withVisits([...doneOrders(), ...repeatedOnConstructionDay()]).filter((row) => !isBelowToday || doneDay(row) !== state.today);
  return html`
    ${sectionHead('끝난 것', '날짜별', isBelowToday ? '' : 'is-first')}
    ${rows.length ? dayGroupsHtml(rows, state.today, doneListRow, 'foms-cmp-list') : emptyNote('끝난 것이 없습니다')}`;
}

function todaySection(): Html {
  const orders = doneTodayOrders().sort(byDoneTime);
  const visits = visitsOn(state.today);
  const count = orders.length + visits.length;
  return html`
    ${sectionHead('오늘 끝낸 것', `${count}건`, 'is-first')}
    ${orders.map((order) => todayCard(order, state.canUpload))}
    ${visits.length ? html`<div class="foms-cmp-list">${visits.map(visitPhoneRow)}</div>` : ''}
    ${count ? '' : emptyNote('오늘 끝낸 집이 아직 없습니다')}`;
}

function installerList(): Html {
  const isToday = state.tab === 'today';
  const orders = openAsOrders();
  return html`
    ${isToday ? todaySection() : ''}
    ${isToday || state.tab === 'done' ? doneSection(isToday) : ''}
    ${isToday || state.tab === 'as' ? [
      sectionHead('가야 할 AS', `${orders.length}건`, isToday ? 'is-gap' : 'is-first'),
      ...(orders.length ? orders.map(asVisitCard) : [emptyNote('가야 할 AS 가 없습니다')]),
    ] : ''}`;
}

function salesWeekSection(): Html {
  const orders = doneThisWeekOrders().sort(byDoneDayDesc);
  return html`
    ${sectionHead('이번 주 시공 끝난 고객', `${orders.length}건`, 'is-first')}
    ${orders.length ? orders.map(salesWeekCard) : emptyNote('이번 주에 시공이 끝난 고객이 없습니다')}`;
}

function salesAsSection(): Html {
  const orders = openAsOrders();
  return html`
    ${sectionHead('AS 진행 중', `${orders.length}건`, state.tab === 'as' ? 'is-first' : '')}
    ${orders.length ? orders.map(salesAsCard) : emptyNote('진행 중인 AS 가 없습니다')}`;
}

function salesList(): Html {
  if (state.tab === 'week') return html`${salesWeekSection()}${salesAsSection()}`;
  if (state.tab === 'as') return salesAsSection();
  return state.tab === 'done' ? doneSection(false) : NOTHING;
}

function managerDoneRow(row: Row): Html {
  if (row.isVisit) return visitPhoneRow(row);
  return numberedRow(row, joinDots([firstWorker(row), salesManagerText(row)]) || '-', constructionChips(row));
}

function managerDoneSection(): Html {
  const rows = finishedRows(state.day);
  const isWeek = state.day === 'all';
  return html`
    ${sectionHead('완료', doneCountLabel(rows, isWeek), 'is-first')}
    ${dayNavHtml({ today: state.today, selected: state.day, countOn: finishedCount, attr: 'data-cmp-day' })}
    ${rows.length
      ? dayGroupsHtml(rows, state.today, managerDoneRow, 'foms-cmp-list is-done-top is-boss')
      : emptyNote(isWeek ? '이번 주에 완료된 시공이 없습니다' : '이날 완료된 시공이 없습니다')}`;
}

function managerOpenAsRow(order: Order): Html {
  const when = order.as_visit_date ? `${order.as_visit_date.slice(5, 10)} 방문` : '방문 날짜 미정';
  return numberedRow(order, joinDots([when, asWorker(order), asText(order)]), AS_OPEN_CHIP, 'as');
}

function managerDoneAsRow(order: Order): Html {
  const sub = joinDots([dayWord(doneDay(order), state.today), asWorker(order), asText(order)]);
  return numberedRow(order, sub, asDoneChip(allPhotoCount(order)));
}

function managerAsSection(): Html {
  const open = openAsOrders();
  const done = asDoneThisWeek();
  const rows = [...open.map(managerOpenAsRow), ...done.map(managerDoneAsRow)];
  return html`
    ${sectionHead('AS', `접수 ${open.length} · 끝 ${done.length}`, 'is-gap')}
    ${rows.length ? html`<div class="foms-cmp-list is-as-top is-boss">${rows}</div>` : emptyNote('AS 가 없습니다')}`;
}

function listHtml(): Html {
  if (state.view === 'boss') return html`${managerDoneSection()}${managerRemakeSection()}${managerAsSection()}`;
  return html`${state.view === 'sales' ? salesList() : installerList()}${remakeSection()}`;
}

/** '더 지난 것 보기'는 끝난 것이 보이는 탭에서, 아직 안 불러왔을 때만 보인다. 찾는 중이면 이미 모두 찾은 결과다. */
function canLoadOlder(isSearching: boolean): boolean {
  if (isSearching || state.olderLoaded || state.view === 'boss') return false;
  return state.tab === 'done' || (state.view === 'field' && state.tab === 'today');
}

export function renderPhone(root: HTMLElement, isSearching: boolean): void {
  drawTabs(root);
  drawRing(root);
  const list = root.querySelector('#erp-completion-list');
  if (list) setHtml(list, listHtml());
  const more = root.querySelector<HTMLElement>('[data-cmp-more]');
  if (more) more.hidden = !canLoadOlder(isSearching);
}
