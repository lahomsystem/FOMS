/** 내역 표의 품목 줄마다 회계팀이 다는 체크. 누가 언제 체크했는지 그 사람의 색으로 보인다. */

import { add, chip, make } from '../dom';
import type { DayLine, StaleTick, Tick } from '../line-types';
import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Person } from '../types';
import { shortTime } from './edited';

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
function colorOf({ color }: Tick): number {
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

/** 저장하지 못하면 체크를 되돌린다. 남이 먼저 눌렀거나 마감한 달이면 지금 자료를 다시 받는다. */
async function send(tab: Tab, worker: string, item: ItemLine, box: HTMLInputElement): Promise<void> {
  const isOn = box.checked;
  box.disabled = true;
  try {
    await saveTick(tab, worker, item, isOn);
  } catch (error) {
    const { message, status } = error as RequestFailed;
    box.checked = !isOn;
    box.disabled = false;
    toast(tab.root, message);
    if (status !== 409) return;
  }
  await reload(tab);
}

function badge(tick: Tick): HTMLSpanElement {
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

function tickCell(tab: Tab, worker: string, item: ItemLine): HTMLTableCellElement {
  const { tick, tick_stale: stale } = item.line;
  const box = make('input', 's-ipt-box');
  box.type = 'checkbox';
  box.checked = !!tick;
  box.disabled = !canWrite(tab, item.day);
  box.setAttribute('aria-label', tick ? '체크 풀기' : '체크하기');
  box.addEventListener('change', () => { void send(tab, worker, item, box); });
  const note = tick ? badge(tick) : stale && staleNote(stale);
  return add(make('td', 's-ipt-cell'), add(make('label', 's-ipt-lab'), box), note);
}

/** 창 머리에 적는 체크한 줄 수. 품목 줄만 세고, 하나도 없으면 null 이다. */
export function tickCount({ days = [] }: Person): HTMLSpanElement | null {
  const lines = days.flatMap((day) => day.lines ?? []);
  const ticked = lines.filter((line) => line.tick).length;
  if (!lines.length) return null;
  return make('span', `s-ipp-meta s-ipt-count${ticked === lines.length ? ' is-all' : ''}`, `체크 ${ticked}/${lines.length}줄`);
}

/** 표의 이름 옆에 다는 알약. 다 체크했으면 체크한 사람을 그 사람의 색으로 적고, 아니면 체크한 줄 수를 적는다. */
export function tickBadge({ days = [] }: Person): HTMLSpanElement | null {
  const lines = days.flatMap((day) => day.lines ?? []);
  const ticks = lines.flatMap(({ tick }) => tick ?? []);
  const last = ticks[ticks.length - 1];
  if (!lines.length) return null;
  if (!last || ticks.length < lines.length) {
    return chip(`체크 ${ticks.length}/${lines.length}`, 'warn', `품목 ${lines.length}줄 가운데 ${ticks.length}줄을 체크했습니다.`);
  }
  const names = [...new Set(ticks.map(({ by }) => by).filter(Boolean))];
  const node = make('span', `s-ipt-badge s-ip-tickall s-ipt-b${colorOf(last)}`, `✓ ${names.join(' · ') || '체크함'}`);
  node.title = `품목 ${lines.length}줄을 모두 체크했습니다.`;
  return node;
}

function addTickCell(tab: Tab, worker: string, row: HTMLTableRowElement, columnCount: number): void {
  const item = itemLines.get(row);
  const first = row.cells[0];
  if (item) {
    row.insertBefore(tickCell(tab, worker, item), row.firstChild);
    if (item.line.tick) row.classList.add('s-ipt-row', `s-ipt-c${colorOf(item.line.tick)}`);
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
