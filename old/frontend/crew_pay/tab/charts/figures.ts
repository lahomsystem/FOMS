/** 받은 자료를 막대로 바꿔 그린다. 서버가 준 금액을 더하기만 한다. */

import type { DayLine, YearMonth } from '../line-types';
import type { Tab } from '../state';
import { manualSum } from '../sums';
import type { Day, Person, Year, YearPerson } from '../types';
import { daysInMonth, shortDay, signed, weekday, won } from '../words';
import type { Amount } from '../words';
import { drawAcross, drawColumns } from './bars';
import type { AcrossBar, Column } from './bars';
import { SERIES } from './frame';
import type { Frame } from './frame';
import { sayEmpty } from './shapes';
import type { Tip } from './shapes';

/** 시공비 · 운임 · 추가. `SERIES` 와 같은 차례다. */
type Parts = [work: number, freight: number, extras: number];

const PEOPLE_SIZE = { labelWidth: 46, pitch: 28, thick: 16, endWidth: 88 };
const CATEGORY_SIZE = { labelWidth: 78, pitch: 40, thick: 22, endWidth: 74 };
const PEOPLE_LABEL = '시공자별 금액 가로 막대 그래프';
const NO_CATEGORY = '분류 없음';
/** 날짜는 촘촘해서 사흘마다 적는다. */
const DAYS_PER_TICK = 3;

/** 빈 값은 0 으로 본다. */
const amountOf = (value: Amount): number => Number(value || 0);
const twoDigits = (value: number): string => String(value).padStart(2, '0');
const addUp = ([work, freight, extras]: Parts): number => work + freight + extras;

function partsTip(title: string, parts: Parts): Tip {
  if (!(addUp(parts) > 0)) return { title, rows: [['시공 없음', '']] };
  return { title, rows: [...SERIES.map((name, at) => [name, `${won(parts[at])}원`, at + 1] as const), ['합계', `${won(addUp(parts))}원`]] };
}

function sayAllEmpty({ people, days, categories }: Frame, text: string): void {
  for (const place of [people, days, categories]) sayEmpty(place, text);
}

const byTotal = (a: { total?: Amount }, b: { total?: Amount }): number => amountOf(b.total) - amountOf(a.total);

function yearColumn(year: string | number, month: number, found: YearMonth | undefined): Column {
  const parts: Parts = [amountOf(found?.construction), amountOf(found?.freight), amountOf(found?.extras)];
  const total = addUp(parts);
  const tip = partsTip(`${year}년 ${month}월`, parts);
  if (total > 0) tip.rows.push(['상태', found?.closed ? '마감한 달' : '마감 전(지금 셈)']);
  return { tick: `${month}월`, every: 1, total, values: parts, tip };
}

function yearPersonBar({ name, total, net }: YearPerson): AcrossBar {
  const value = amountOf(total);
  return { label: name, value, end: won(value), tip: { title: name, rows: [['합계', `${won(total)}원`, 1], ['실지급액', `${won(net)}원`]] } };
}

/** 한 해는 달마다 한 칸씩 열두 칸으로 그린다. */
export function drawYear(tab: Tab, frame: Frame): void {
  const { months = [], people = [], year = '' }: Year = tab.year?.data ?? {};
  if (!months.length) {
    sayAllEmpty(frame, '이 해에는 시공 내역이 없습니다.');
    return;
  }
  const shownYear = year || tab.state.year;
  const found = new Map(months.map((month) => [month.month, month]));
  const columns = Array.from({ length: 12 }, (_month, at) => yearColumn(shownYear, at + 1, found.get(`${shownYear}-${twoDigits(at + 1)}`)));
  drawColumns(frame.days, columns, '월별 금액 세로 막대 그래프');
  if (people.length) drawAcross(frame.people, [...people].sort(byTotal).map(yearPersonBar), PEOPLE_SIZE, PEOPLE_LABEL);
  else sayEmpty(frame.people, '이 해에는 시공 내역이 없습니다.');
  sayEmpty(frame.categories, '제품 분류별 비중은 월이나 일을 고르면 볼 수 있습니다.');
}

function personBar({ worker, construction, freight, extras, adjustment, total }: Person): AcrossBar {
  const value = amountOf(total);
  const tip: Tip = { title: worker, rows: [['시공비', `${won(construction)}원`, 1], ['운임', `${won(freight)}원`, 2], ['추가', `${won(extras)}원`, 3]] };
  if (Number(adjustment)) tip.rows.push(['지난달 조정', `${signed(adjustment)}원`]);
  tip.rows.push(['합계', `${won(total)}원`]);
  return { label: worker, value, end: won(value), tip };
}

/** 확인이 필요하거나 가지 않은 AS 는 넣지 않는다. */
const visitAmount = ({ absent, checks, amount }: DayLine): number => (absent || checks?.length ? 0 : amountOf(amount));

function partsOf(day: Day): Parts {
  const visits = (day.as_lines ?? []).reduce((sum, line) => sum + visitAmount(line), 0);
  return [
    amountOf(day.product_amount) + amountOf(day.fill) + visits + manualSum(day, 'work'),
    amountOf(day.freight) + manualSum(day, 'freight'),
    amountOf(day.extras_total),
  ];
}

function dayColumns(month: string, days: readonly Day[]): Column[] {
  const sums = new Map<string, Parts>();
  for (const day of days) {
    const sum = sums.get(day.day) ?? [0, 0, 0];
    const [work, freight, extras] = partsOf(day);
    sums.set(day.day, [sum[0] + work, sum[1] + freight, sum[2] + extras]);
  }
  return Array.from({ length: daysInMonth(month) }, (_day, at) => {
    const date = `${month}-${twoDigits(at + 1)}`;
    const parts = sums.get(date) ?? [0, 0, 0];
    return { tick: at + 1, every: DAYS_PER_TICK, total: addUp(parts), values: parts, tip: partsTip(`${shortDay(date)} (${weekday(date)})`, parts) };
  });
}

/** 금액이 정해진 제품만 분류마다 더한다. */
function categorySums(days: readonly Day[]): [string, number][] {
  const sums: Record<string, number> = {};
  for (const { category, amount, checks } of days.flatMap(({ lines }) => lines ?? [])) {
    if (amount === null || amount === undefined || checks?.length) continue;
    const name = category || NO_CATEGORY;
    sums[name] = (sums[name] ?? 0) + amountOf(amount);
  }
  return Object.entries(sums).filter(([, sum]) => sum > 0);
}

function drawCategories(place: HTMLElement, days: readonly Day[]): void {
  const sums = categorySums(days);
  const total = sums.reduce((sum, [, amount]) => sum + amount, 0);
  if (!total) {
    sayEmpty(place, '시공비가 잡힌 제품이 없습니다.');
    return;
  }
  const bars = sums.sort(([, a], [, b]) => b - a).map(([name, amount]): AcrossBar => {
    const percent = amount / total * 100;
    return { label: name, value: amount, end: `${Math.round(percent)}%`, tip: { title: name, rows: [['시공비', `${won(amount)}원 · ${percent.toFixed(1)}%`, 1]] } };
  });
  drawAcross(place, bars, CATEGORY_SIZE, '제품 분류별 비중 가로 막대 그래프');
}

/** 고른 시공자와 이름 찾기는 거치지 않고, 받은 사람을 모두 그린다. */
export function drawMonth({ state }: Tab, frame: Frame): void {
  const people = state.data?.people ?? [];
  if (!people.length) {
    sayAllEmpty(frame, '이 기간에는 시공 내역이 없습니다.');
    return;
  }
  const days = people.flatMap((person) => person.days ?? []);
  drawAcross(frame.people, [...people].sort(byTotal).map(personBar), PEOPLE_SIZE, PEOPLE_LABEL);
  drawColumns(frame.days, dayColumns(state.month, days), '날짜별 금액 세로 막대 그래프');
  drawCategories(frame.categories, days);
}
