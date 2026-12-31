/**
 * 지사로 정산하는 분의 내역 창. 내역 표를 실측 · 시공과 AS · 운영비용 세 묶음으로 나누고, 위에는 알림과 보기 단추, 아래에는 합계표를 붙인다.
 * 지사가 아닌 분의 창은 건드리지 않는다.
 */

import { add, make } from '../dom';
import type { Child } from '../dom';
import { detailRows, textButton } from '../panel/small-table';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Person } from '../types';
import { won } from '../words';
import type { Amount } from '../words';
import { openMeasureAdd } from './measure-dialogs';
import { branchNotices } from './notices';
import { measureRow, monthlyRow } from './rows';
import { sumTable } from './sum-table';
import type { Branch, Measure } from './types';
import { PART, viewBar } from './views';

const NO_MEASURE = '실측한 집이 없습니다. 주문의 담당자가 이 지사이고 실측일이 이 달인 집이 여기에 나옵니다.';

interface Group {
  part: 'measure' | 'install' | 'monthly';
  title: string;
  /** 날짜로 볼 때처럼 묶음 합계를 보이지 않을 때는 null 이다. */
  sum?: Amount;
  columns: number;
  button?: Child;
}

/** 머리 줄이 든 묶음 하나. */
function groupOf({ part, title, sum = null, columns, button }: Group): HTMLTableSectionElement {
  const cell = make('td', '', title);
  cell.colSpan = columns;
  add(cell, sum !== null && make('span', 's-ipb-sum', `${won(sum)}원`), button);
  const group = make('tbody', 's-ipb-part');
  group.setAttribute(PART, part);
  return add(group, add(make('tr', 's-ipb-head'), cell));
}

function measuresShown({ state }: Tab, { measures = [] }: Branch): Measure[] {
  return state.mode === 'day' && state.day ? measures.filter(({ day }) => day === state.day) : measures;
}

function jobCount({ days = [] }: Person): number {
  return days.reduce((count, day) => count
    + (day.lines?.length ?? 0) + (day.as_lines?.length ?? 0) + (day.remake_lines?.length ?? 0) + (day.manuals?.length ?? 0), 0);
}

function emptyRow(columns: number): HTMLTableRowElement {
  const cell = make('td', 's-ipb-empty', NO_MEASURE);
  cell.colSpan = columns;
  return add(make('tr'), cell);
}

/** 내역 표에 묶음 셋을 끼운다. */
function splitTable(tab: Tab, person: Person, branch: Branch, jobs: HTMLElement, shown: readonly Measure[]): void {
  const table = jobs.parentElement as HTMLTableElement;
  const columns = table.querySelector<HTMLTableRowElement>('thead tr')?.cells.length ?? 0;
  const hasTicks = table.getAttribute('data-ipt') === '1';
  const byDay = tab.state.mode === 'day';
  const canAdd = canWrite(tab, null);
  const counted = shown.filter(({ status }) => status === 'ok').length;
  const measures = groupOf({
    part: 'measure', title: `실측 ${counted}건`, sum: byDay ? null : branch.measure_total, columns,
    button: canAdd && !byDay && textButton('s-ipp-addbtn s-ipb-plus', '+ 실측 더하기', () => openMeasureAdd(tab, person)),
  });
  add(measures, ...(shown.length ? shown.map((measure) => measureRow(tab, person, measure, hasTicks)) : [emptyRow(columns)]));
  jobs.setAttribute(PART, 'install');
  jobs.before(measures, groupOf({ part: 'install', title: `시공 · AS ${jobCount(person)}건`, sum: byDay ? null : branch.install_total, columns }));
  if (!byDay && (branch.monthly || canAdd)) add(table, add(groupOf({ part: 'monthly', title: '운영비용', columns }), monthlyRow(tab, person, hasTicks)));
}

/** 체크 칸까지 붙은 다음, 창을 그리는 맨 마지막에 부른다. */
export function drawBranch(tab: Tab, person: Person, body: HTMLElement): void {
  const { branch } = person;
  if (!branch) return;
  const jobs = detailRows(body);
  const table = jobs.parentElement as HTMLTableElement;
  const shown = measuresShown(tab, branch);
  table.classList.add('is-branch');
  for (const head of table.querySelectorAll('thead th')) {
    if (head.textContent === '제품') head.textContent = '제품 · 거리';
  }
  splitTable(tab, person, branch, jobs, shown);
  table.before(...branchNotices(tab, person, branch, shown), viewBar(tab, person, table));
  if (tab.state.mode !== 'day') table.after(sumTable(person, branch));
}
