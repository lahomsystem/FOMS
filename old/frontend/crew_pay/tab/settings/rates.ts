/** 설정의 단가표: 적용 시작일, 하루 최소 자수, 분류마다의 1자 단가. */

import { add, chip, make } from '../dom';
import { dateInput, numberInput, plainNumberInput, textInput } from '../fields';
import { withCommas } from '../number-box';
import type { HeightRule, PriceVersion } from '../types';
import { actions, button, cell, marked, markedRow, moneyOf, settingBox, settingTable, valueOf } from './kit';

/** 하루 최소 자수를 비워 두었을 때 쓰는 값. 서버도 같은 값을 넣는다. */
const DEFAULT_MIN_UNITS = 5;
const MOST_MIN_UNITS = 20;
const ISLAND = '아일랜드';

/** 높이 조건은 보여 주기만 한다. */
function heightText(category: string, rules: readonly HeightRule[]): string {
  const texts = rules.flatMap((rule) => {
    if (rule.from === category) return `높이 ${rule.max_height} 초과 또는 높이 조건 없음`;
    return rule.to === category ? `${rule.from} 중 높이 ${rule.max_height} 이하` : [];
  });
  if (!texts.length && category === ISLAND) texts.push('부엌가구 중 아일랜드');
  return texts.join(' · ') || '없음';
}

function priceCell(category: string, price?: number): HTMLTableCellElement {
  return cell('num', marked(numberInput(price, '원'), 'data-ip-rate', `${category} 1자 단가`));
}

function rateRow(category: string, price: number | undefined, rules: readonly HeightRule[]): HTMLTableRowElement {
  const row = markedRow('data-ip-rate-row');
  row.setAttribute('data-ip-cat-name', category);
  return add(row, cell('', make('b', '', category)), priceCell(category, price), cell('s-ip-set-height', heightText(category, rules)));
}

export function newRateRow(): HTMLTableRowElement {
  return add(
    markedRow('data-ip-rate-row'),
    cell('', marked(textInput('', '분류 이름'), 'data-ip-cat', '새 분류 이름')),
    priceCell('새 분류'),
    cell('s-ip-set-height', button('지우기', 'data-ip-del', { tone: 'sm', edits: true })),
  );
}

function minUnitsInput(units: number | null | undefined): HTMLInputElement {
  const box = marked(plainNumberInput(withCommas(units ?? DEFAULT_MIN_UNITS)), 'data-ip-min', '하루 최소 자수');
  box.type = 'number';
  box.step = '0.5';
  box.min = '0.5';
  box.max = String(MOST_MIN_UNITS);
  box.inputMode = 'decimal';
  box.classList.add('s-ip-set-in--min');
  // 숫자 전용 칸은 커서를 옮길 수 없어 쉼표 칸을 쓰지 못한다. 숫자와 점만 남기는 일은 같다.
  box.addEventListener('input', () => {
    const tidied = withCommas(box.value);
    if (tidied !== box.value) box.value = tidied;
  });
  return box;
}

function versionLine(version: PriceVersion, saved: boolean): HTMLDivElement {
  const date = marked(dateInput(version.effective_date), 'data-ip-date', '적용 시작일');
  date.setAttribute('data-ip-original', version.effective_date || '');
  const mark = saved ? chip(`제${version.effective_date}판`, 'ok') : chip('아직 없음', 'warn');
  return add(
    make('div', 's-ip-set-meta'),
    add(make('label'), make('b', '', '적용 시작일 '), date),
    add(make('span', 's-ip-set-ver', '표 버전 '), mark),
    add(make('label'), make('b', '', '하루 최소 자수 '), minUnitsInput(version.min_day_units), '자'),
  );
}

/** `saved` 는 저장해 둔 단가표가 하나라도 있는지다. */
export function rateBox(version: PriceVersion, saved: boolean, categories: readonly string[], rules: readonly HeightRule[]): HTMLElement {
  const { table, body } = settingTable(['분류', '#1자 단가(원)', '높이 조건'], 'data-ip-rates');
  add(body, ...categories.map((category) => rateRow(category, version.rates?.[category], rules)));
  const history = make('div', 's-ip-set-hist');
  history.setAttribute('data-ip-history-box', '1');
  history.hidden = true;
  return add(
    settingBox('① 단가표', '1자(30cm) 단가입니다. 부가세 별도.'),
    versionLine(version, saved),
    table,
    make('p', 's-ip-set-help', '날짜를 그대로 두면 지금 단가표를 고치고, 새 날짜로 바꾸면 새 단가표가 따로 생깁니다.'),
    actions(
      button('새 버전으로 저장', 'data-ip-save', { tone: 'pri' }),
      button('지난 버전 보기', 'data-ip-history'),
      button('+ 분류 추가', 'data-ip-add-rate', { edits: true }),
    ),
    history,
  );
}

const categoryOf = (row: Element): string => row.getAttribute('data-ip-cat-name') || valueOf(row, 'data-ip-cat');

/** 단가표에 있는 분류. 새로 넣은 칸의 이름도 들어간다. */
export function categoriesIn(form: ParentNode): string[] {
  const names = Array.from(form.querySelectorAll('[data-ip-rate-row]'), categoryOf);
  return [...new Set(names.filter(Boolean))];
}

/** 단가를 비워 둔 분류는 넣지 않는다. 0 원은 그대로 넣는다. */
export function collectRates(form: ParentNode): Record<string, number> {
  const rates: Record<string, number> = {};
  for (const row of form.querySelectorAll('[data-ip-rate-row]')) {
    const category = categoryOf(row);
    if (!category) continue;
    if (category in rates) throw new Error(`단가표에 '${category}' 분류가 두 번 있습니다.`);
    const price = moneyOf(valueOf(row, 'data-ip-rate'), `'${category}' 단가`);
    if (price !== null) rates[category] = price;
  }
  return rates;
}

export function collectMinUnits(form: ParentNode): number {
  const text = valueOf(form, 'data-ip-min');
  const units = text === '' ? DEFAULT_MIN_UNITS : Number(text);
  if (units > 0 && units <= MOST_MIN_UNITS && Number.isInteger(units * 2)) return units;
  throw new Error('하루 최소 자수는 0.5자부터 20자까지, 0.5자 단위로 적어 주세요.');
}
