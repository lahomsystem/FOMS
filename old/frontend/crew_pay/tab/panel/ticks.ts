/** 내역 표의 품목 줄마다 회계팀이 다는 체크. 두 사람이 체크하면 확인 완료이고 줄이 잠긴다. */

import { add, chip, make } from '../dom';
import type { DayLine, StaleTick, TickMark } from '../line-types';
import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Person } from '../types';
import { shortTime } from './edited';
import { textButton } from './small-table';

/** 회계팀 여덟 가지와 관리자 한 가지. 마지막이 관리자 색이다. */
const COLOR_COUNT = 9;
const DETAIL_TABLE = 'table.s-ipp-det:not(.s-ipa-tbl):not(.s-ipp-adjtbl)';
const HAS_TICKS = 'data-ipt';
/** 머리 줄이 없는 표의 칸 수. */
const COLUMN_COUNT = 9;

interface ItemLine {
  day: string;
  line: DayLine;
}

const itemLines = new WeakMap<HTMLTableRowElement, ItemLine>();

/** 체크를 달 품목 줄이라고 적어 둔다. 적지 않은 줄에는 빈 칸이 들어간다. */
export function markItemLine(row: HTMLTableRowElement, day: string, line: DayLine): void {
  itemLines.set(row, { day, line });
}

/** 모르는 색 번호는 관리자 색으로 본다. */
function colorOf({ color }: TickMark): number {
  const number = Number(color);
  return number >= 0 && number < COLOR_COUNT ? Math.floor(number) : COLOR_COUNT - 1;
}

function saveTick(tab: Tab, worker: string, { day, line }: ItemLine, isOn: boolean): Promise<unknown> {
  const { item_name, units, amount, tick, tick_stale: stale } = line;
  if (!isOn) return request('POST', `${tab.urls.ticks}/${encodeURIComponent(String(tick?.id))}/void`, {});
  return request('POST', tab.urls.ticks, {
    work_date: day, worker_name: worker, order_id: line.order_id, item_ref: line.item_ref,
    snapshot: { item_name, units, amount }, replaces: stale ? stale.id : null,
  });
}

/** 저장하지 못하면 `undo` 로 되돌린다. 남이 먼저 눌렀거나 마감한 달이면 지금 자료를 다시 받는다. */
async function send(tab: Tab, control: HTMLButtonElement | HTMLInputElement, save: () => Promise<unknown>, undo?: () => void): Promise<void> {
  control.disabled = true;
  try {
    await save();
  } catch (error) {
    const { message, status } = error as RequestFailed;
    undo?.();
    control.disabled = false;
    toast(tab.root, message);
    if (status !== 409) return;
  }
  await reload(tab);
}

function badge(tick: TickMark): HTMLSpanElement {
  const text = [tick.by, shortTime(tick.at ?? '')].filter(Boolean).join(' · ') || '체크함';
  const node = make('span', `s-ipt-badge s-ipt-b${colorOf(tick)}`, text);
  node.title = `${tick.by || ''} 님이 체크했습니다`;
  return node;
}

function staleNote({ by, at, what }: StaleTick): HTMLSpanElement {
  const known = [by, shortTime(at ?? '')].filter(Boolean);
  const note = make('span', 's-ipt-stale', known.length ? ['체크 뒤 고침', ...known].join(' · ') : '체크 뒤 내용이 바뀌었습니다');
  note.title = `${what || '고침'} — 다시 확인하고 체크해 주세요.`;
  return note;
}

function boxLabel({ tick }: DayLine, isOn: boolean): string {
  if (tick?.done) return '확인 완료';
  if (isOn) return '체크 풀기';
  return tick ? '두 번째로 체크하기' : '체크하기';
}

/** 다른 사람만 체크한 줄은 비워 둔다. 누르면 두 번째 체크가 된다. */
function tickBox(tab: Tab, worker: string, item: ItemLine, isOpen: boolean): HTMLInputElement {
  const { tick } = item.line;
  const box = make('input', 's-ipt-box');
  box.type = 'checkbox';
  box.checked = !!tick && (!!tick.done || !!tick.mine || !isOpen);
  box.disabled = !!tick?.done || !isOpen;
  box.setAttribute('aria-label', boxLabel(item.line, box.checked));
  box.addEventListener('change', () => {
    const isOn = box.checked;
    void send(tab, box, () => saveTick(tab, worker, item, isOn), () => { box.checked = !isOn; });
  });
  return box;
}

/** 두 사람의 체크를 함께 푼다. */
function releaseButton(tab: Tab, item: ItemLine): HTMLButtonElement {
  const button = textButton('s-ipp-addbtn', '확인 풀기', () => { void send(tab, button, () => saveTick(tab, '', item, false)); });
  return button;
}

function tickCell(tab: Tab, worker: string, item: ItemLine): HTMLTableCellElement {
  const { tick, tick_stale: stale } = item.line;
  const isOpen = canWrite(tab, item.day);
  const cell = add(make('td', 's-ipt-cell'), add(make('label', 's-ipt-lab'), tickBox(tab, worker, item, isOpen)));
  if (!tick) return add(cell, stale && staleNote(stale));
  return add(cell,
    make('span', `s-ipt-state${tick.done ? ' is-done' : ''}`, tick.done ? '확인 완료' : '1/2 체크'),
    badge(tick),
    tick.second && badge(tick.second),
    !!tick.done && isOpen && releaseButton(tab, item));
}

/** 확인 완료한 줄은 고칠 수 없다. 누르면 고치던 금액과 알약은 글로 남기고 나머지 단추는 뺀다. */
function lockRow(row: HTMLTableRowElement): void {
  row.querySelectorAll('.s-ipp-menu').forEach((menu) => menu.remove());
  row.querySelectorAll('button').forEach((button) => {
    const isMoney = button.classList.contains('s-ipp-amtlink');
    const isChip = button.classList.contains('s-ipp-chipbtn');
    if (isMoney || isChip) button.before(make('span', isMoney ? 's-ipp-amt' : 's-ip-chip s-ip-chip--warn', button.textContent ?? ''));
    button.remove();
  });
  row.classList.add('s-ipt-row', 's-ipt-locked');
}

/** 창 머리에 적는, 두 사람이 모두 체크한 줄 수. 품목 줄만 세고, 하나도 없으면 null 이다. */
export function tickCount({ days = [] }: Person): HTMLSpanElement | null {
  const lines = days.flatMap((day) => day.lines ?? []);
  const ticked = lines.filter((line) => line.tick?.done).length;
  if (!lines.length) return null;
  return make('span', `s-ipp-meta s-ipt-count${ticked === lines.length ? ' is-all' : ''}`, `체크 ${ticked}/${lines.length}줄`);
}

/** 표의 이름 옆에 다는 알약. 다 체크했으면 체크한 사람을 그 사람의 색으로 적고, 아니면 체크한 줄 수를 적는다. */
export function tickBadge({ days = [] }: Person): HTMLSpanElement | null {
  const lines = days.flatMap((day) => day.lines ?? []);
  const ticks = lines.flatMap(({ tick }) => (tick?.done ? tick : []));
  const last = ticks[ticks.length - 1];
  if (!lines.length) return null;
  if (!last || ticks.length < lines.length) {
    return chip(`체크 ${ticks.length}/${lines.length}`, 'warn', `품목 ${lines.length}줄 가운데 ${ticks.length}줄을 두 분이 모두 체크했습니다.`);
  }
  const names = [...new Set(ticks.flatMap(({ by, second }) => [by, second?.by]).filter(Boolean))];
  const node = make('span', `s-ipt-badge s-ip-tickall s-ipt-b${colorOf(last)}`, `✓ ${names.join(' · ') || '체크함'}`);
  node.title = `품목 ${lines.length}줄을 두 분이 모두 체크했습니다.`;
  return node;
}

function addTickCell(tab: Tab, worker: string, row: HTMLTableRowElement, columnCount: number): void {
  const item = itemLines.get(row);
  const first = row.cells[0];
  if (item) {
    if (item.line.tick?.done) lockRow(row);
    row.insertBefore(tickCell(tab, worker, item), row.firstChild);
  } else if (first && row.cells.length === 1) {
    first.colSpan = columnCount;
  } else if (first && row.classList.contains('s-ipm-form')) {
    first.colSpan = 2; // 직접 넣는 줄은 날짜 칸이 체크 자리까지 쓴다.
  } else {
    row.insertBefore(make('td', 's-ipt-cell'), row.firstChild);
  }
}

/** 창을 다 그린 뒤 내역 표 맨 앞에 체크 칸을 넣는다. 나중에 끼운 줄도 칸 수를 맞춘다. */
export function addTickColumn(tab: Tab, { worker }: Person): void {
  const table = tab.boxes.panel.querySelector<HTMLTableElement>(DETAIL_TABLE);
  if (!table || table.hasAttribute(HAS_TICKS)) return;
  table.setAttribute(HAS_TICKS, '1');
  const columns = table.querySelector('colgroup');
  const head = table.querySelector<HTMLTableRowElement>('thead tr');
  columns?.insertBefore(make('col', 's-ipp-col0'), columns.firstChild);
  head?.insertBefore(make('th', 's-ipt-th', '체크'), head.firstChild);
  const columnCount = head?.cells.length ?? COLUMN_COUNT;
  const rows = table.querySelector('tbody')?.rows ?? [];
  for (const row of Array.from(rows)) addTickCell(tab, worker, row, columnCount);
}
