/** 내역 창의 머리. 이름과 지급 방식, 금액, 엑셀과 앞뒤 넘기기 단추를 세 줄로 보인다. */

import { add, chip, make } from '../dom';
import type { ChipTone } from '../dom';
import type { Tab } from '../state';
import { manualSum } from '../sums';
import { taxTypeOf } from '../table/people';
import type { Day, Person, Tax, TaxType } from '../types';
import { signed, TAX_CHIPS, TAX_NOTES, units, won } from '../words';
import { excelButton, panelState } from './adjust';
import { tickCount } from './ticks';

/** 앞뒤 넘기기 단추와 닫기 단추의 이름표. */
export const STEP = 'data-settlement-ip-step';
export const CLOSE = 'data-settlement-ip-pclose';

const TAX_TONES: Readonly<Record<TaxType, ChipTone>> = { WITHHOLD_3_3: 'vio', VAT_10: 'info', NONE: 'ok', UNSET: 'warn' };

/** `tip` 은 마우스를 올리거나 초점을 옮기면 나온다. */
function figure(label: string, value: string, { tip = '', isBig = false } = {}): HTMLSpanElement {
  const node = add(make('span', 's-ipp-fig'), make('span', 's-ipp-k', label), make('b', isBig ? 's-ipp-big' : '', value));
  if (tip) {
    node.title = tip;
    node.tabIndex = 0;
  }
  return node;
}

/** 소득세와 지방소득세를 한 칸으로 합쳐 보이고, 나눈 금액은 설명에 적는다. */
function withheld(tax: Tax): HTMLSpanElement {
  const income = Number(tax.tax_income ?? tax.income);
  const local = Number(tax.tax_local ?? tax.local);
  return figure('3.3% 공제', `− ${won(income + local)}원`, {
    tip: `소득세 3% ${won(income)}원 · 지방소득세 0.3% ${won(local)}원. ${TAX_NOTES.WITHHOLD_3_3}`,
  });
}

function taxFigure({ tax, tax_type: type }: Person): HTMLSpanElement | null {
  if (!tax) return null;
  if (type === 'WITHHOLD_3_3') return withheld(tax);
  return type === 'VAT_10' ? figure('부가세 10%', `+ ${won(tax.vat)}원`) : null;
}

const sum = (days: readonly Day[], count: (day: Day) => number): number => days.reduce((total, day) => total + count(day), 0);

function lineCount({ lines = [], as_lines: visits = [], remake_lines: remakes = [], manuals = [] }: Day): number {
  return lines.length + visits.length + remakes.length + manuals.length;
}

function closeButton(): HTMLButtonElement {
  const button = make('button', 's-ipp-x', '×');
  button.type = 'button';
  button.setAttribute(CLOSE, '1');
  button.setAttribute('aria-label', '내역 닫기 (Esc)');
  return button;
}

function nameLine(person: Person): HTMLDivElement {
  const { worker, tax_type: type, days = [] } = person;
  const tax = taxTypeOf(type);
  // 하루치를 먼저 묶어 더하면 소수 끝자리가 달라져 0.1자 갈린다. 옛 화면과 같은 차례로 더한다.
  const allUnits = days.reduce((total, day) => total + Number(day.units || 0) + manualSum(day, 'units'), 0);
  return add(make('div', 's-ipp-ph1'),
    make('h3', '', worker),
    chip(TAX_CHIPS[tax], TAX_TONES[tax]),
    make('span', 's-ipp-meta', `${days.length}일 · ${units(allUnits)}자 · ${sum(days, lineCount)}건`),
    tickCount(person),
    closeButton());
}

function moneyLine(person: Person): HTMLDivElement {
  const { construction, freight, extras, adjustment, total, pay } = person;
  const parts = [`시공비 ${won(construction)}원`, `운임 ${won(freight)}원`, `추가 ${won(extras)}원`];
  if (Number(adjustment)) parts.push(`조정 ${signed(adjustment)}원`);
  return add(make('div', 's-ipp-ph2'),
    figure('합계', `${won(total)}원`, { tip: parts.join(' + ') }),
    taxFigure(person),
    figure('실지급액', pay === null || pay === undefined ? '—' : `${won(pay)}원`, { isBig: true }));
}

function stepButton(text: string, step: number, isEnd: boolean): HTMLButtonElement {
  const button = make('button', 's-ipp-btn', text);
  button.type = 'button';
  button.setAttribute(STEP, String(step));
  button.disabled = isEnd;
  return button;
}

/** 표에 보이지 않는 사람을 열었으면 앞뒤를 알 수 없어 둘 다 잠근다. */
function buttonLine(tab: Tab, person: Person): HTMLDivElement {
  const { order } = tab.state;
  const at = order.indexOf(person.worker_key);
  const needsTax = (person.tax_type || 'UNSET') === 'UNSET';
  return add(make('div', 's-ipp-ph3'),
    ...panelState(tab, person),
    needsTax && make('span', 's-ipp-phint', '지급 방식을 정하면 세금과 실지급액이 계산됩니다. 시공비 설정에서 정해 주세요.'),
    add(make('span', 's-ipp-push'), excelButton(person),
      stepButton('← 이전 사람', -1, at <= 0),
      stepButton('다음 사람 →', 1, at < 0 || at >= order.length - 1)));
}

export function panelHead(tab: Tab, person: Person): HTMLDivElement {
  return add(make('div', 's-ipp-ph'), nameLine(person), moneyLine(person), buttonLine(tab, person));
}
