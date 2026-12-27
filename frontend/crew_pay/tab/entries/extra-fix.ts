/** 이미 넣은 추가 금액을 고치거나 빼는 창. 나눠 넣은 것은 모두 바꿀지 이 사람 것만 바꿀지 고르게 한다. */

import { openDialog } from '../dialog';
import { add, make } from '../dom';
import { checkedIn, field, fieldHelp, numberInput, radio, textArea } from '../fields';
import { askToUndo } from '../panel/undo';
import { request } from '../server';
import type { Tab } from '../state';
import type { Person } from '../types';
import { readWon, shortDay, won } from '../words';
import { contextOf } from './extra';
import type { ExtraTarget } from './extra-form';
import { SplitField, isMoney, matesOf } from './extra-split';
import type { SplitMode } from './extra-split';
import type { ExtraLine } from './types';

const PICK_FIRST = '모두 똑같이 다시 나눌지, 이 사람만 고칠지 먼저 골라 주세요.';
const BAD_AMOUNT = '금액을 0 이상의 숫자로 적어 주세요.';
const PICK_REMOVE = '누구 것을 뺄지 고르고 까닭을 적어 주세요.';
const KEPT = ['order_id', 'item_ref', 'extra_key', 'qty'] as const;

const isEmpty = (value: unknown): boolean => value === null || value === undefined || value === '';

class ExtraFixForm {
  private readonly split: SplitField | null;
  private readonly whole: HTMLInputElement;
  private readonly own: HTMLInputElement;
  private readonly wholeRow: HTMLDivElement;
  private readonly ownRow: HTMLDivElement;
  private readonly note: HTMLParagraphElement;
  private readonly need = fieldHelp('', true);
  private readonly memo: HTMLTextAreaElement;

  constructor(private readonly extra: ExtraLine, target: ExtraTarget, worker: string) {
    const mates = extra.item_ref && extra.item_ref === target.item_ref ? matesOf(target) : [];
    this.split = mates.length ? new SplitField(mates, worker, '') : null;
    this.note = this.split?.note ?? fieldHelp();
    this.whole = numberInput(extra.split?.total ?? extra.amount);
    this.own = numberInput(extra.amount);
    this.wholeRow = field('나누기 전 금액 (원)', this.whole);
    this.ownRow = field('이 사람 금액 (원)', this.own);
    this.memo = textArea(extra.reason || '');
  }

  draw(body: HTMLElement): void {
    add(body, this.split?.row, this.wholeRow, this.ownRow, this.note, this.need, field('메모', this.memo));
  }

  private get mode(): SplitMode {
    return this.split ? this.split.mode : 'ONE';
  }

  private get amount(): number | null {
    return readWon((this.mode === 'SPLIT' ? this.whole : this.own).value);
  }

  /** 고른 대로 칸을 바꾸고, 저장을 막을 까닭이 있으면 준다. */
  refresh(): string {
    const isSplit = this.mode === 'SPLIT';
    this.wholeRow.hidden = !isSplit;
    this.ownRow.hidden = isSplit;
    this.split?.tell(this.amount);
    const blocked = !this.mode ? PICK_FIRST : isMoney(this.amount) ? '' : BAD_AMOUNT;
    this.need.textContent = blocked;
    return blocked;
  }

  values(): object {
    const kept = Object.fromEntries(KEPT.filter((key) => !isEmpty(this.extra[key])).map((key) => [key, this.extra[key]]));
    return {
      reason: this.memo.value.trim() || null,
      amount: this.amount,
      replaces: this.extra.entry_id,
      ...kept,
      ...(this.split || this.extra.split ? { together: this.mode } : {}),
    };
  }
}

export function openExtraFix(tab: Tab, person: Person, day: string, extra: ExtraLine, target: ExtraTarget): void {
  const { worker } = person;
  const form = new ExtraFixForm(extra, target, worker);
  const count = isEmpty(extra.qty) ? '' : ` ×${Number(extra.qty)}`;
  openDialog(tab, {
    title: '추가 금액 고치기',
    context: [...contextOf(person, day, target), `${extra.label || '추가 금액'}${count} · 지금 ${won(extra.amount)}원`],
    okText: '저장',
    build: (body) => form.draw(body),
    onInput: () => { form.refresh(); },
    check: () => form.refresh(),
    onOk: () => request('POST', tab.urls.entries, { kind: 'EXTRA', work_date: day, worker_name: worker, ...form.values() }),
  });
}

export function openExtraRemove(tab: Tab, { worker }: Person, day: string, { amount, entry_id: entryId, split }: ExtraLine): void {
  const title = '추가 금액 빼기';
  const context = [`${worker} · ${shortDay(day)} · ${won(amount)}원`];
  if (!split) {
    askToUndo(tab, entryId as number, { title, context, okText: '빼기' });
    return;
  }
  const who = add(make('div', 's-ip-modes'),
    radio('ip-ex-remove', 'SPLIT', '같이 나눈 분 것도 모두 빼기'), radio('ip-ex-remove', 'ONE', '이 사람 것만 빼기'));
  const reason = textArea('', '까닭');
  openDialog(tab, {
    title,
    context,
    okText: '빼기',
    build: (body) => { add(body, field('누구 것을 뺄까요?', who), field('까닭 (꼭 적어 주세요)', reason)); },
    check: () => checkedIn(who) && reason.value.trim() ? '' : PICK_REMOVE,
    onOk: () => request('POST', `${tab.urls.entries}/${entryId}/void`, { reason: reason.value.trim(), together: checkedIn(who) === 'SPLIT' }),
  });
}
