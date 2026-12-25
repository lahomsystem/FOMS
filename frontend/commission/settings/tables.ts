/** 프리랜서 목록과 한 사람의 요율 이력을 표로 그린다. */

import { make, refill } from '../lib/dom';
import { type MonthlyRate, percentText, RATE_KEYS } from './rates';
import type { Freelancer } from './server';

const TAX_LABELS: Record<string, string> = { WITHHOLD_3_3: '3.3% 공제 지급', VAT_10: '부가세 10% 더해 지급', NONE: '세금 없음' };
const HISTORY_COLUMNS = 5;

export interface ListActions {
  onPick: (userId: number) => void;
  /** 고칠 수 없는 사람의 화면에는 주지 않는다. 그러면 고치기 단추가 없다. */
  onEdit?: (userId: number) => void;
}

export function taxLabel(type: string): string {
  return TAX_LABELS[type] ?? type;
}

function button(className: string, text: string, onClick: () => void): HTMLButtonElement {
  const node = make('button', className, text);
  node.type = 'button';
  node.addEventListener('click', onClick);
  return node;
}

function accountText({ name, username, user_active: isOn }: Freelancer): string {
  return `${name}${username ? ` (${username})` : ''}${isOn ? '' : ' · 꺼진 계정'}`;
}

function listRow(person: Freelancer, isSelected: boolean, { onPick, onEdit }: ListActions): HTMLElement {
  const pick = button('btn btn-link btn-sm p-0', person.match_name, () => onPick(person.user_id));
  pick.title = '요율 이력 보기';
  const rate = person.current_rate;
  const row = make('tr', isSelected ? 'is-selected' : '', [
    make('td', '', [pick]),
    make('td', '', accountText(person)),
    make('td', '', person.start_month),
    ...RATE_KEYS.map((key) => make('td', 'foms-sf__num', rate ? percentText(rate[key]) : '없음')),
    make('td', '', taxLabel(person.tax_type)),
    make('td', '', person.active ? '켜짐' : '꺼짐'),
  ]);
  if (onEdit) row.append(make('td', '', [button('btn btn-outline-secondary btn-sm', '고치기', () => onEdit(person.user_id))]));
  return row;
}

export function drawList(body: Element, people: readonly Freelancer[], selected: number | null, actions: ListActions): void {
  refill(body, people.map((person) => listRow(person, person.user_id === selected, actions)));
}

function historyRow(rate: MonthlyRate): HTMLElement {
  return make('tr', '', [
    make('td', '', `${rate.effective_month}부터`),
    ...RATE_KEYS.map((key) => make('td', 'foms-sf__num', percentText(rate[key]))),
    make('td', '', (rate.at ?? '').slice(0, 16).replace('T', ' ')),
  ]);
}

/** 새로 바꾼 요율부터 보인다. */
export function drawHistory(body: Element, rates: readonly MonthlyRate[]): void {
  if (rates.length) {
    refill(body, [...rates].reverse().map(historyRow));
    return;
  }
  const empty = make('td', 'text-muted', '아직 요율이 없어요.');
  empty.colSpan = HISTORY_COLUMNS;
  refill(body, [make('tr', '', [empty])]);
}
