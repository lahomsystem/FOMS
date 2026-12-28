/** 품목 하나의 시공자를 바꾸거나 그 품목을 시공비에서 빼는 창. 주문의 시공자 칸은 바꾸지 않는다. */

import { askReason, openDialog } from '../dialog';
import type { ContextLine } from '../dialog';
import { add, make } from '../dom';
import { keptSettings, settingsOf } from '../issues/settings-cache';
import type { DayLine } from '../line-types';
import { request } from '../server';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Person } from '../types';
import { shortDay } from '../words';

/** 서버가 한 품목에 받는 시공자 수. */
const MOST_WORKERS = 6;

interface NameBox {
  label: HTMLLabelElement;
  box: HTMLInputElement;
}

/** 이 달에서 `matches` 에 맞는 줄이 있는 기사님들. 하나도 못 찾으면 창에 열린 기사님이다. */
export function namesWith(tab: Tab, person: Person, matches: (line: DayLine, day: string) => boolean): string[] {
  const people = tab.state.data?.people ?? [person];
  const found = people.filter(({ days = [] }) => days.some(({ day, lines = [] }) => lines.some((line) => matches(line, day))));
  return found.length ? [...new Set(found.map(({ worker }) => worker))] : [person.worker];
}

function namesOnItem(tab: Tab, person: Person, day: string, line: DayLine): string[] {
  return namesWith(tab, person, (other, otherDay) => otherDay === day
    && other.order_id === line.order_id && other.item_ref === line.item_ref);
}

/** 정할 때의 품목 이름과 자수를 함께 보내, 나중에 품목이 바뀌면 서버가 알아채게 한다. */
function pickBody(day: string, line: DayLine, pick: object): object {
  const { order_id, item_ref, item_name, item_units, worker_pick_entry_id: replaces } = line;
  const body = { kind: 'WORKER', work_date: day, order_id, item_ref, snapshot: { item_name, item_units }, ...pick };
  return replaces ? { ...body, replaces } : body;
}

function contextOf(day: string, line: DayLine, names: readonly string[]): ContextLine[] {
  return [
    { bold: `${shortDay(day)} · `, text: `${line.customer_name || ''} · ${line.item_name || ''}` },
    `지금 시공자: ${names.join(' · ')}`,
  ];
}

function nameBox(name: string, checked: boolean): NameBox {
  const box = make('input', 's-ipi-who-box');
  box.type = 'checkbox';
  box.value = name;
  box.checked = checked;
  return { box, label: add(make('label', 's-ipi-who-name'), box, make('span', '', name)) };
}

function nameGroup(boxes: readonly NameBox[], hasRoster: boolean): HTMLDivElement {
  const group = add(make('div', 's-ipi-who s-ipp-whopick'), ...boxes.map(({ label }) => label),
    !hasRoster && make('span', 's-ipi-who-none', '설정에 기사님이 없습니다. 설정에서 먼저 넣어 주세요.'));
  group.setAttribute('role', 'group');
  group.setAttribute('aria-label', '시공자 고르기');
  return group;
}

function countProblem(count: number): string {
  if (!count) return '시공자를 한 명 이상 골라 주세요.';
  return count > MOST_WORKERS ? `시공자는 ${MOST_WORKERS}명까지 고를 수 있습니다.` : '';
}

function openWorkers(tab: Tab, person: Person, day: string, line: DayLine): void {
  const now = namesOnItem(tab, person, day, line);
  const roster = keptSettings(tab)?.workers ?? [];
  const names = new Set([...roster.map((worker) => worker?.name).filter(Boolean), ...now]);
  const boxes = [...names].map((name) => nameBox(name, now.includes(name)));
  const chosen = () => boxes.filter(({ box }) => box.checked).map(({ box }) => box.value);
  const split = make('p', 's-ipi-split');
  openDialog(tab, {
    title: '시공자 바꾸기',
    okText: '바꾸기',
    context: contextOf(day, line, now),
    build: (body) => {
      add(body, make('p', 's-ip-hint', '이 품목만 바뀝니다. 주문의 시공자 칸은 그대로 둡니다. 여러 명을 고르면 자수 · 시공비를 똑같이 나눕니다.'),
        nameGroup(boxes, roster.length > 0), split);
    },
    onInput: () => {
      const count = chosen().length;
      split.textContent = count > 1 ? `자수 · 시공비를 ${count}명이 똑같이 나눕니다` : '';
      split.hidden = count < 2;
    },
    check: () => countProblem(chosen().length),
    onOk: () => request('POST', tab.urls.entries, pickBody(day, line, { workers: chosen() })),
  });
}

/** 설정의 기사님 이름이 있어야 고를 수 있으니, 설정을 못 읽으면 창을 열지 않는다. */
export async function changeWorkers(tab: Tab, person: Person, day: string, line: DayLine): Promise<void> {
  try {
    await settingsOf(tab);
  } catch (error) {
    toast(tab.root, (error as Error).message);
    return;
  }
  openWorkers(tab, person, day, line);
}

export function dropItem(tab: Tab, person: Person, day: string, line: DayLine): void {
  const now = namesOnItem(tab, person, day, line);
  askReason(tab, {
    title: '이 품목 빼기',
    okText: '빼기',
    context: contextOf(day, line, now),
    hint: `이 품목을 시공비와 운임에서 뺍니다. ${now.join(' · ')} 님 내역에 "시공자 지움"으로 남고, [되돌리기]로 다시 넣을 수 있습니다.`,
    run: (reason) => request('POST', tab.urls.entries, pickBody(day, line, { workers: [], cleared: true, reason })),
  });
}
