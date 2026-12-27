/** 내역 창의 가불: 금액 줄의 숫자, 날짜 표의 줄, 가불을 적는 상자. 돈은 서버가 준 값을 그대로 보인다. */

import { add, chip, make } from '../dom';
import type { Child } from '../dom';
import { reload } from '../load';
import { groupDigits } from '../number-box';
import { request } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Advance } from '../line-types';
import type { Person } from '../types';
import { readWon, won } from '../words';
import { dateCell, dayRange, detailRows, koreanToday, placeRow, textButton } from './small-table';

const VOID_REASON = '가불을 지움';

/** 상자에 쓰던 값. 창은 다시 받을 때마다 새로 그려지므로 따로 둔다. */
interface Draft {
  workerKey: string;
  isOpen: boolean;
  date: string;
  amount: string;
  memo: string;
}

const drafts = new WeakMap<Tab, Draft>();

/** 다른 기사님으로 넘어가면 새로 시작한다. */
function draftOf(tab: Tab, person: Person): Draft {
  const kept = drafts.get(tab);
  if (kept?.workerKey === person.worker_key) return kept;
  const draft = { workerKey: person.worker_key, isOpen: false, date: '', amount: '', memo: '' };
  drafts.set(tab, draft);
  return draft;
}

function handIcon(): HTMLElement {
  const icon = make('i', 'fas fa-hand-holding-dollar');
  icon.setAttribute('aria-hidden', 'true');
  return icon;
}

/* 금액 줄 */

function figure(label: string, text: string, className = ''): HTMLSpanElement {
  return add(make('span', 's-ipp-fig s-ipa-fig'), make('span', 's-ipp-k', label), make('b', className, text));
}

function addFigures(person: Person, line: HTMLElement): void {
  const given = Number(person.advance_total || 0);
  const carried = Number(person.advance_carry_in || 0);
  if (!(given > 0 || carried > 0)) return;
  const left = person.pay_after_advance ?? null;
  add(line,
    carried > 0 && figure('지난달 가불', `− ${won(carried)}`),
    given > 0 && figure('가불', `− ${won(given)}`),
    figure('남은 실지급액', left === null ? '—' : `${won(left)}원`, 's-ipp-big'));
}

/* 가불을 적는 상자 */

function textBox(className: string, value: string, label: string): HTMLInputElement {
  const box = make('input', `s-ipa-in ${className}`);
  box.value = value;
  box.setAttribute('aria-label', label);
  return box;
}

function fieldRow(label: string, box: HTMLElement, hint: Child = null): HTMLDivElement {
  return add(make('div', 's-ipa-frow'), make('label', 's-ipa-fl', label), box, hint);
}

const hintText = (text: string): HTMLSpanElement => make('span', 's-ipa-hint', text);

class AdvanceBox {
  readonly root = make('div', 's-ipa-box');
  readonly amount: HTMLInputElement;
  private readonly date: HTMLInputElement;
  private readonly memo: HTMLInputElement;
  private readonly message = make('div', 's-ipa-say');
  private readonly buttons: HTMLButtonElement[];

  constructor(private readonly tab: Tab, private readonly person: Person, private readonly draft: Draft) {
    this.date = this.dateBox();
    this.amount = textBox('s-ipa-in--amt', draft.amount, '금액');
    this.amount.inputMode = 'numeric';
    groupDigits(this.amount);
    this.memo = textBox('s-ipa-in--memo', draft.memo, '메모');
    this.memo.maxLength = 200;
    this.buttons = [
      textButton('s-ipa-btn s-ipa-btn--p', '가불 저장', () => { void this.save(); }),
      textButton('s-ipa-btn', '닫기', () => this.close()),
    ];
    this.keepTyped();
    this.message.hidden = true;
    add(this.root,
      add(make('h4', 's-ipa-h'), handIcon(), ` 가불 적기 · ${person.worker} 기사님`),
      fieldRow('드린 날', this.date, hintText('이 날이 든 달의 시공비에서 뺍니다.')),
      fieldRow('금액', this.amount, hintText(' 원')),
      fieldRow('메모(사무실만 봄)', this.memo),
      add(make('div', 's-ipa-btns'), ...this.buttons),
      this.message);
    this.root.setAttribute('data-advance-box', '1');
  }

  /** 처음 값은 이번 달이면 오늘, 지난 달이면 그 달 마지막 날이다. */
  private dateBox(): HTMLInputElement {
    const box = make('input', 's-ipa-in s-ipa-in--date');
    box.type = 'date';
    const range = dayRange(this.tab.state.month);
    if (range) {
      box.min = range.first;
      box.max = range.last;
    }
    box.value = this.draft.date || (range?.last ?? koreanToday());
    box.setAttribute('aria-label', '드린 날');
    return box;
  }

  private keepTyped(): void {
    for (const name of ['date', 'amount', 'memo'] as const) {
      this[name].addEventListener('input', () => { this.draft[name] = this[name].value; });
    }
  }

  private say(text: string, bad = false): void {
    this.message.textContent = text;
    this.message.hidden = !text;
    this.message.classList.toggle('is-bad', bad);
  }

  private refuse(text: string, box: HTMLInputElement): void {
    this.say(text, true);
    box.focus();
  }

  private lock(locked: boolean): void {
    for (const button of this.buttons) button.disabled = locked;
  }

  private async save(): Promise<void> {
    const { tab, person, draft } = this;
    const day = this.date.value.trim();
    const amount = readWon(this.amount.value);
    const memo = this.memo.value.trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return this.refuse('드린 날을 2026-12-08 처럼 연-월-일로 적어 주세요.', this.date);
    if (!amount) return this.refuse('금액을 0원보다 크게, 숫자로 적어 주세요.', this.amount);
    this.lock(true);
    this.say('저장하는 중입니다…');
    try {
      await request('POST', tab.urls.entries, { kind: 'ADVANCE', work_date: day, worker_name: person.worker, amount, reason: memo });
    } catch (error) {
      this.say((error as Error).message, true);
      this.lock(false);
      return;
    }
    Object.assign(draft, { isOpen: false, date: '', amount: '', memo: '' });
    await reload(tab);
    toast(tab.root, '가불을 적었습니다.');
  }

  private close(): void {
    this.draft.isOpen = false;
    drawBox(this.tab, this.person);
  }
}

function openButton(tab: Tab, person: Person): HTMLButtonElement {
  const button = textButton('s-ipp-btn s-ipa-open', '', () => {
    draftOf(tab, person).isOpen = true;
    drawBox(tab, person);
  });
  if (!canWrite(tab, null)) { // 가불은 일 마감과 상관없다.
    button.disabled = true;
    button.title = '마감한 달에는 가불을 적을 수 없습니다.';
  }
  return add(button, handIcon(), ' 가불 적기');
}

/** 단추와 상자를 지금 상태로 다시 그린다. 창의 다른 곳은 건드리지 않는다. */
function drawBox(tab: Tab, person: Person): void {
  const { panel } = tab.boxes;
  const body = panel.querySelector('.s-ipp-panelbody');
  const draft = draftOf(tab, person);
  if (!body) return;
  for (const node of panel.querySelectorAll('.s-ipa-box, .s-ipa-open')) node.remove();
  panel.querySelector('.s-ipp-ph3 .s-ipp-push')?.prepend(openButton(tab, person));
  if (!draft.isOpen || !canWrite(tab, null)) return;
  const box = new AdvanceBox(tab, person, draft);
  body.prepend(box.root);
  box.amount.focus();
}

/* 날짜 표의 줄 */

async function dropAdvance(tab: Tab, advance: Advance, button: HTMLButtonElement): Promise<void> {
  button.disabled = true;
  try {
    await request('POST', `${tab.urls.entries}/${encodeURIComponent(advance.id)}/void`, { reason: VOID_REASON });
  } catch (error) {
    button.disabled = false;
    toast(tab.root, (error as Error).message);
    return;
  }
  await reload(tab);
  toast(tab.root, '가불을 지웠습니다.');
}

function advanceRow(tab: Tab, advance: Advance): HTMLTableRowElement {
  const what = add(make('td', 's-ipa-what'), chip('가불', 'warn'), advance.memo && ` ${advance.memo}`);
  what.colSpan = 4;
  const end = make('td', 's-ipa-end');
  if (canWrite(tab, null)) {
    const button = textButton('s-ipa-btn s-ipa-btn--sm', '지우기', () => { void dropAdvance(tab, advance, button); });
    end.append(button);
  }
  return add(make('tr', 's-ipa-row'), dateCell(advance.date), add(make('td'), make('span', 's-ipp-oid', '—')),
    what, make('td', 's-ipp-num', `− ${won(advance.amount)}`), end);
}

/** 내역 창을 다 그린 뒤 부른다. 내역 창 머리와 몸통이 이미 화면에 붙어 있어야 한다. */
export function drawAdvances(tab: Tab, person: Person, body: HTMLElement): void {
  const line = tab.boxes.panel.querySelector<HTMLElement>('.s-ipp-ph2');
  if (line) addFigures(person, line);
  const advances = person.advances ?? [];
  if (advances.length) {
    const rows = detailRows(body);
    for (const advance of advances) placeRow(rows, advanceRow(tab, advance), advance.date);
  }
  drawBox(tab, person);
}
