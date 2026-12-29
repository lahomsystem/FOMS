/** 눌러서 고치는 금액, 직접 고친 금액의 자취, 하루 최소 자수 채움을 담은 시공비 칸. */

import { add, chip, make } from '../dom';
import { dayFixButton, lineFixButton } from '../entries/override';
import type { Amount, AsLine, DayLine, DetailRow, EditRecord } from '../line-types';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Day, Person } from '../types';
import { dayMinimum, dayMinText, shortDay, won } from '../words';
import { editedNote, lineEditVerb } from './edited';
import { firstPayNote } from './remake';
import { remakeMoney } from './remake-line';
import { smallText, textButton } from './small-table';
import { askToUndo } from './undo';

/** 내역 표의 한 줄. 줄이 하나도 없는 날은 하루 줄 하나를 둔다. */
export type TableRow = DetailRow | { kind: 'day'; line: DayLine };

interface Overridden {
  /** 자동으로 계산한 금액. */
  auto: Amount;
  entryId: number | null | undefined;
  /** 무엇의 금액인지. */
  what: string;
  record: EditRecord | null | undefined;
  /** 고친 사람 옆에 쓸 글. */
  verb: string;
  /** 되돌리는 창에 덧붙일 글. */
  undoNote?: string;
}

function dress(button: HTMLButtonElement, className: string, text: string, label: string): HTMLButtonElement {
  button.className = className;
  button.textContent = text;
  button.setAttribute('aria-label', label);
  return button;
}

/** 고칠 수 있으면 눌러서 고치는 밑줄 글로, 아니면 그냥 글로 보인다. */
export function moneyText(tab: Tab, day: string, amount: Amount, label: string, fixButton: () => HTMLButtonElement): HTMLElement {
  if (!canWrite(tab, day)) return make('span', 's-ipp-amt', won(amount));
  return dress(fixButton(), 's-ipp-amtlink', won(amount), label);
}

/** 채움과 보류를 알리는 노란 알약. 고칠 수 있으면 눌러서 고친다. */
export function moneyChip(tab: Tab, day: string, text: string, tip: string, fixButton: () => HTMLButtonElement): HTMLElement {
  if (!canWrite(tab, day)) return chip(text, 'warn', tip);
  const button = dress(fixButton(), 's-ip-chip s-ip-chip--warn s-ipp-chipbtn', text, `${text} 고치기`);
  button.title = tip;
  return button;
}

/** 직접 고친 금액 아래에 원래 금액, 고친 사람, 되돌리기 단추를 둔다. */
export function overriddenBox(tab: Tab, person: Person, day: string, { auto, entryId, what, record, verb, undoNote }: Overridden): HTMLSpanElement {
  const autoText = auto === null || auto === undefined ? '없음' : `${won(auto)}원`;
  const tip = `${what}을 직접 고쳤습니다. 자동으로 셈한 금액은 ${autoText}입니다.`;
  return add(make('span', 's-ipp-ovr'),
    add(smallText(''), make('s', '', won(auto)), ' 원래 금액'),
    add(make('span', 's-ipp-ovrrow'), chip('직접 고침', 'edit', tip)),
    editedNote([{ record, what: verb }]),
    canWrite(tab, day) && !!entryId && textButton('s-ipp-addbtn s-ipp-undo', `${what} 자동으로 되돌리기`, () => askToUndo(tab, entryId, {
      title: `${what} 자동으로 되돌리기`,
      context: [`${person.worker} · ${shortDay(day)}`],
      okText: '되돌리기',
      hint: `직접 고친 금액을 지우고 자동으로 셈한 금액으로 돌립니다.${undoNote ? ` ${undoNote}` : ''}`,
    })));
}

function missingUnits(day: Day): string {
  const missing = Math.round((dayMinimum(day) - Number(day.units || 0)) * 10) / 10;
  return missing > 0 ? missing.toFixed(1) : '0.0';
}

/** 하루 최소 자수를 채우지 않았고 미루거나 고치지도 않은 날에는 없다. */
function fillBox(tab: Tab, person: Person, day: Day): HTMLDivElement | null {
  const { fill, fill_auto: auto, fill_entry_id: entryId, fill_held: held, fill_overridden: isFixed, fill_override_record: record } = day;
  if ((auto === null || auto === undefined) && !held && !isFixed) return null;
  const box = make('div', 's-ipp-fillbox');
  const minimum = dayMinText(day);
  const fixButton = () => dayFixButton(tab, person, day, 'FILL');
  if (held) {
    const reason = typeof held === 'string' ? `${held} ` : '';
    return add(box, moneyChip(tab, day.day, `${minimum} 채움 보류`, `${reason}금액을 모르는 줄이 있어 채움을 미뤘습니다.`, fixButton));
  }
  return add(box,
    moneyChip(tab, day.day, `${minimum}까지 +${missingUnits(day)}자`, `눌러서 ${minimum} 채움 금액을 고칩니다`, fixButton),
    smallText(`+ ${won(fill)}원${isFixed ? '' : ' · 그날 평균 단가'}`),
    isFixed && overriddenBox(tab, person, day.day, { auto, entryId, what: `${minimum} 채움`, record, verb: `${minimum} 채움 고침` }));
}

function asMoney(tab: Tab, day: string, line: AsLine): HTMLElement {
  return moneyText(tab, day, line.amount, 'AS 줄 확인', () => textButton('', '', () => tab.parts.issues.confirmVisit({
    day, orderId: line.order_id as number, slot: line.slot_worker || '', worker: line.worker ?? undefined, entryId: line.entry_id ?? undefined,
  })));
}

function itemMoney(tab: Tab, person: Person, day: string, line: DayLine): (HTMLElement | null | false)[] {
  const { amount, auto_amount: auto, overridden: isFixed, override_entry_id: entryId, override_record: record } = line;
  return [
    moneyText(tab, day, amount, '시공비 직접 고치기', () => lineFixButton(tab, person, day, line)),
    !!isFixed && overriddenBox(tab, person, day, { auto, entryId, what: '이 줄 시공비', record, verb: lineEditVerb(line) }),
    firstPayNote(person, day, line),
  ];
}

function rowMoney(tab: Tab, person: Person, day: string, row: TableRow): (HTMLElement | null | false)[] {
  if (row.kind === 'line') return itemMoney(tab, person, day, row.line);
  if (row.kind === 'as') return [asMoney(tab, day, row.line)];
  return row.kind === 'remake' ? [remakeMoney(tab, day, row.line)] : [];
}

/** 하루의 첫 줄에는 채움을 함께 보인다. */
export function workCell(tab: Tab, person: Person, day: Day, row: TableRow, isFirst: boolean): HTMLTableCellElement {
  return add(make('td', 's-ipp-num'), ...rowMoney(tab, person, day.day, row), isFirst && fillBox(tab, person, day));
}
