/** 재시공이 있다는 표시. 처음 시공한 줄, 내역 창 머리, 표의 이름 옆에 단다. */

import { add, chip, make } from '../dom';
import type { DayLine, RemakeLine, RemakeOrder } from '../line-types';
import type { Tab } from '../state';
import type { Person } from '../types';
import { shortDay } from '../words';
import { smallText } from './small-table';

/** 아직 금액을 정하지 않은 재시공 줄의 제품 칸에 단다. */
export const UNDECIDED = 'data-remake-open';

/** 여럿이 함께 가서 금액을 다른 기사님 줄에서 정한다. */
export function isPaidElsewhere({ payer, worker }: RemakeLine): boolean {
  return !!payer && payer !== worker;
}

export function isUndecided(line: RemakeLine): boolean {
  return !line.decided && !isPaidElsewhere(line);
}

function remakesOf({ days = [] }: Person): RemakeLine[] {
  return days.flatMap((day) => day.remake_lines ?? []);
}

function markChip(text: string): HTMLSpanElement {
  const mark = chip(text, 'remake');
  mark.classList.add('s-ipp-chg');
  return mark;
}

const covers = ({ refs = [] }: RemakeOrder, { item_ref: ref }: DayLine): boolean => !refs.length || refs.includes(ref ?? '');

/** 이 줄을 시공한 뒤에 다시 간 재시공. */
function laterVisits(person: Person, day: string, line: DayLine): RemakeLine[] {
  return remakesOf(person).filter((visit) => visit.order_id === line.order_id && visit.day > day && covers(visit, line));
}

function unscheduled(line: DayLine): RemakeOrder[] {
  return (line.remake_open ?? []).filter((order) => covers(order, line));
}

/** 다시 만드는 것의 이름. 품목 이름으로 시작하면 그 뒤만 쓴다. */
function partText({ items = [] }: RemakeOrder, { item_name: itemName }: DayLine): string {
  const names = items.map((item) => {
    const name = item ?? '';
    return (itemName && name.startsWith(itemName) && name.slice(itemName.length).trim()) || name;
  }).filter(Boolean);
  return names.length ? `${names.join(', ')} 장만` : '이 장만';
}

/** 처음 시공한 줄에 다는 재시공 칩. 재시공이 없으면 null 이다. */
export function remakeMarks(person: Person, day: string, line: DayLine): HTMLDivElement | null {
  const texts = [
    ...laterVisits(person, day, line).map((visit) => `${shortDay(visit.day)} 재시공 · ${partText(visit, line)}`),
    ...unscheduled(line).map((order) => `재시공 접수 · ${partText(order, line)}`),
  ];
  return texts.length ? add(make('div', 's-ipp-chiprow'), ...texts.flatMap((text) => [markChip(text), ' '])) : null;
}

/** 재시공이 있어도 처음 시공비는 그대로라고 시공비 아래에 적는다. */
export function firstPayNote(person: Person, day: string, line: DayLine): HTMLSpanElement | null {
  return laterVisits(person, day, line).length || unscheduled(line).length ? smallText('처음 시공비 그대로') : null;
}

function scrollToUndecided(panel: HTMLElement): void {
  panel.querySelector(`[${UNDECIDED}]`)?.closest('tr')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
}

/** 금액을 정할 재시공이 남았다는 칩. 누르면 그 첫 줄로 내려간다. */
export function undecidedChip({ boxes }: Tab, person: Person): HTMLElement | null {
  const count = remakesOf(person).filter(isUndecided).length;
  if (!count) return null;
  const jump = markChip(`재시공 금액 정하기 ${count}건`);
  jump.setAttribute('role', 'button');
  jump.tabIndex = 0;
  jump.addEventListener('click', () => scrollToUndecided(boxes.panel));
  jump.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    scrollToUndecided(boxes.panel);
  });
  return jump;
}

export function remakeCountChip(person: Person): HTMLElement | null {
  const count = remakesOf(person).length;
  return count ? markChip(`재시공 ${count}건`) : null;
}
