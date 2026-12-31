/** 명세서 한 장에 적을 글을 고른다. 돈은 서버가 준 값을 쓰고, 날짜 줄만 그날 금액을 더해 보인다. 고객 이름과 주소는 넣지 않는다. */

import type { Branch } from '../branch/types';
import type { DayLine, ManualLine } from '../line-types';
import type { Day, Month, Person, Tax } from '../types';
import { dayMinText, koreanDay, netPay, shortDay, weekday, won } from '../words';
import type { Amount } from '../words';

export interface Row {
  name: string;
  meta: string;
  amount: string;
}

export interface DaySheet {
  label: string;
  meta: string;
  amount: string;
  rows: Row[];
}

export interface Line {
  name: string;
  amount: string;
}

export interface Sheet {
  worker: string;
  month: string;
  /** 아직 마감하지 않았다. */
  open: boolean;
  head: string;
  title: string;
  /** 마감함 · 돈 드림 표시. */
  marks: string[];
  sums: Line[];
  total: string;
  /** 합계에서 빼거나 더하는 세금과 가불. */
  taxes: Line[];
  netLabel: string;
  net: string;
  note: string;
  dayMeta: string;
  days: DaySheet[];
}

interface Work {
  name: string;
  meta: string;
  amount: Amount;
}

const TAX_HEAD: Readonly<Record<string, string>> = { WITHHOLD_3_3: '3.3% 지급', VAT_10: '세금계산서', NONE: '세금 없음' };

const wonText = (value: Amount): string => `${won(value)}원`;
const joined = (parts: readonly string[]): string => parts.filter(Boolean).join(' · ');
const orderNo = ({ order_id: id }: Pick<DayLine, 'order_id'>): string => (id === null || id === undefined ? '' : `주문 ${id}`);

/** 원 단위 정수. 숫자가 아니면 0 이다. */
function whole(value: Amount): number {
  const amount = Number(value);
  return isFinite(amount) ? Math.round(amount) : 0;
}

/** 끝에 붙은 0 을 떼고 "4.5자"처럼 쓴다. 0 이하면 비운다. */
function unitsText(value: Amount): string {
  const amount = Number(value);
  return isFinite(amount) && amount > 0 ? `${amount.toFixed(2).replace(/\.?0+$/, '')}자` : '';
}

/** 금액이 정해졌고 확인할 것이 남지 않은 줄만 명세서에 넣는다. */
function isCounted({ amount, checks }: DayLine): boolean {
  return amount !== null && amount !== undefined && !checks?.length;
}

/** 사람이 고친 줄은 자수와 단가를 곱한 값이 금액과 다를 수 있어 단가를 적지 않는다. */
function productWork(line: DayLine): Work {
  const units = unitsText(line.units);
  const hasPrice = line.unit_price !== null && line.unit_price !== undefined;
  const isEdited = line.overridden || line.units_overridden;
  const meta = units && hasPrice && !isEdited ? `${units} × ${wonText(line.unit_price)}` : units;
  return { name: line.item_name || '시공', meta: joined([orderNo(line), meta]), amount: line.amount };
}

/** 직접 넣은 줄. 운임은 바로 밑에 따로 적는다. */
function manualWorks(line: ManualLine): Work[] {
  const meta = joined([orderNo(line), whole(line.units) ? unitsText(line.units) : '']);
  const work: Work = { name: line.item_name || '시공', meta, amount: line.work };
  return whole(line.freight) ? [work, { name: '운임', meta: orderNo(line), amount: line.freight }] : [work];
}

/** 현장 줄 밑에 붙는 5자 채움 · 운임 · 추가. */
function addedWorks(day: Day): Work[] {
  const minimum = dayMinText(day);
  const works: Work[] = [
    { name: `${minimum}까지 채움`, meta: `${minimum}에 모자란 만큼`, amount: day.fill },
    { name: '운임', meta: day.far_km ? `가장 먼 곳 ${day.far_km}km` : '', amount: day.freight },
    ...(day.extras ?? []).map((extra) => ({ name: '추가', meta: orderNo(extra), amount: extra.amount })),
  ];
  return works.filter(({ amount }) => whole(amount));
}

/** 하루에 한 일. 적을 줄이 없는 날은 뺀다. */
function daySheet(day: Day): DaySheet | null {
  const manuals = day.manuals ?? [];
  const visits = (day.as_lines ?? []).filter((line) => isCounted(line) && !line.absent && line.worker);
  const jobs: Work[] = [
    ...(day.lines ?? []).filter(isCounted).map(productWork),
    ...visits.map((line) => ({ name: 'AS 방문', meta: orderNo(line), amount: line.amount })),
  ];
  const works = [...jobs, ...manuals.flatMap(manualWorks), ...addedWorks(day)];
  if (!works.length) return null;
  const count = jobs.length + manuals.length;
  const units = unitsText(day.units_filled !== undefined ? day.units_filled : day.units);
  return {
    label: `${shortDay(day.day)}(${weekday(day.day)})`,
    meta: joined([count ? `${count}건` : '', units]),
    amount: wonText(works.reduce((sum, { amount }) => sum + whole(amount), 0)),
    rows: works.map(({ name, meta, amount }) => ({ name, meta, amount: wonText(amount) })),
  };
}

/** 지사의 실측 내역 한 묶음. 금액이 정해진 집만 적는다. */
function measureSheet({ measures = [], measure_total: total }: Branch): DaySheet | null {
  const rows = measures.filter(({ status }) => status === 'ok').map(({ day, order_id: order, km, mode, amount }) => {
    const isByKm = km !== null && km !== undefined && mode !== 'amt' && mode !== 'off';
    return { name: `${shortDay(day)} 실측`, meta: `주문 ${order}${isByKm ? ` · ${Number(km).toFixed(1)}km` : ''}`, amount: wonText(amount) };
  });
  return rows.length ? { label: '실측 내역', meta: `${rows.length}건`, amount: wonText(total), rows } : null;
}

/** 지사는 시공비를 실측비 · 운영비용과 나눠 적는다. */
function workLines({ construction, branch }: Person): Line[] {
  if (!branch) return [{ name: '시공비', amount: wonText(construction) }];
  return [
    { name: '시공비', amount: wonText(branch.install_total) }, { name: '실측비', amount: wonText(branch.measure_total) },
    { name: '운영비용', amount: wonText(branch.monthly_total) },
  ];
}

function sumLines(person: Person): Line[] {
  const { freight, extras, adjustment } = person;
  const lines = [
    ...workLines(person), { name: '운임', amount: wonText(freight) }, { name: '추가', amount: wonText(extras) },
  ];
  const change = whole(adjustment);
  if (change) lines.push({ name: '지난달 조정', amount: `${change > 0 ? '+' : '−'} ${wonText(Math.abs(change))}` });
  return lines;
}

function taxLines(type: string | null | undefined, { tax_income, tax_local, vat }: Tax): Line[] {
  if (type === 'VAT_10') return [{ name: '부가세 10%', amount: `+ ${wonText(vat)}` }];
  if (type !== 'WITHHOLD_3_3') return [];
  return [{ name: '소득세 3%', amount: `− ${wonText(tax_income)}` }, { name: '지방소득세 0.3%', amount: `− ${wonText(tax_local)}` }];
}

/** 받을 돈에서 미리 드린 돈. 서버가 준 두 금액의 차이다. */
function advanceLines({ pay, pay_after_advance: left }: Person): Line[] {
  if (pay === null || pay === undefined || left === null || left === undefined) return [];
  const advance = whole(pay) - whole(left);
  return advance > 0 ? [{ name: '가불', amount: `− ${wonText(advance)}` }] : [];
}

function marksOf({ closed_at: closedAt, paid, paid_at: paidAt }: Person, isClosed: boolean): string[] {
  const marks: string[] = [];
  if (isClosed || closedAt) marks.push(closedAt ? `${koreanDay(closedAt)} 마감함` : '마감함');
  if (paid) marks.push(paidAt ? `${koreanDay(paidAt)} 돈 드림` : '돈 드림');
  return marks;
}

function noteText(taxHead: string | undefined, total: number): string {
  if (!taxHead) return '지급 방식을 아직 정하지 않아 받을 금액을 셈하지 못했습니다.';
  return total < 0 ? `이번 달은 받을 금액이 없습니다. 모자란 ${wonText(-total)}은 다음 달 시공비에서 뺍니다.` : '';
}

/** `shownMonth` 는 자료에 달이 적혀 있지 않을 때 쓰는, 지금 보는 달이다. */
export function sheetOf(person: Person, data: Month, shownMonth: string): Sheet {
  const month = data.month || shownMonth;
  const type = person.tax_type;
  const taxHead = TAX_HEAD[type ?? ''];
  const total = whole(person.total);
  const net = netPay(person);
  const days = (person.days ?? []).map(daySheet).filter((day) => day !== null);
  const measures = person.branch ? measureSheet(person.branch) : null;
  return {
    worker: person.worker,
    month,
    open: !data.closed,
    head: `${person.worker} 기사님 · ${taxHead ?? '지급 방식 정하지 않음'}`,
    title: `${month.slice(0, 4)}년 ${Number(month.slice(5, 7))}월 설치 시공비 명세서`,
    marks: marksOf(person, !!data.closed),
    sums: sumLines(person),
    total: wonText(person.total),
    taxes: [...(total > 0 ? taxLines(type, person.tax ?? {}) : []), ...advanceLines(person)],
    netLabel: type === 'VAT_10' ? '세금계산서 금액' : '받을 금액',
    net: net === null || net === undefined ? '—' : wonText(net),
    note: noteText(taxHead, total),
    dayMeta: joined([`${days.length}일`, unitsText(person.units_filled) || '0자']),
    days: measures ? [...days, measures] : days,
  };
}
