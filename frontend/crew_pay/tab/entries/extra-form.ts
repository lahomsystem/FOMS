/** 추가 금액 창의 칸. 보여 주는 금액은 미리 보기이고, 저장할 금액은 서버가 계산한다. */

import { add, make } from '../dom';
import { field, fieldHelp, numberInput, plainNumberInput, textArea } from '../fields';
import { numberIn, withCommas } from '../number-box';
import type { DayLine } from '../line-types';
import type { ExtraItem } from '../types';
import { readDecimal, readWon, won } from '../words';
import { SplitField, matesOf } from './extra-split';
import type { ExtraLine } from './types';

/** 추가 금액을 붙일 품목 줄. */
export type ExtraTarget = Pick<DayLine, 'order_id' | 'item_ref' | 'item_name' | 'customer_name' | 'co_workers'>;

const OWN = 'own';
const UNIT = '건';

const isBad = (value: string | number | null): value is null => value === null || Number.isNaN(value);

function optionText({ label, free_amount, unit_price, unit }: ExtraItem): string {
  return free_amount ? `${label} — 금액을 그때 적음` : `${label} — ${won(unit_price)}원 / ${unit || UNIT}당`;
}

function itemSelect(items: readonly ExtraItem[]): HTMLSelectElement {
  const select = make('select', 's-ip-in s-ip-in--text');
  const put = (value: string, text: string): void => {
    const option = make('option', '', text);
    option.value = value;
    add(select, option);
  };
  items.forEach((item, index) => put(String(index), optionText(item)));
  put(OWN, '직접 적기 — 금액을 적음');
  select.value = items.length ? '0' : OWN;
  return select;
}

/** [−] 개수 [+]. 1 아래로는 내려가지 않는다. */
function stepper(box: HTMLInputElement): HTMLSpanElement {
  const stepButton = (text: string, label: string, change: number): HTMLButtonElement => {
    const button = make('button', 's-ip-step-btn', text);
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.addEventListener('click', () => {
      box.value = withCommas(Math.max(1, (numberIn(box) || 1) + change));
      box.dispatchEvent(new Event('input', { bubbles: true }));
    });
    return button;
  };
  box.classList.add('s-ip-step-in');
  box.setAttribute('aria-label', '개수');
  return add(make('span', 's-ip-stepper'), stepButton('−', '하나 줄이기', -1), box, stepButton('+', '하나 늘리기', 1));
}

/** "사다리차 1회 · 50,000원 — 정산 담당자 11/27 넣음" */
function savedText({ label, qty, amount, created_at, created_by }: ExtraLine, items: readonly ExtraItem[]): string {
  const unit = items.find((item) => item.label === label)?.unit || UNIT;
  const count = qty === null || qty === undefined ? '' : ` ${qty}${unit}`;
  const day = String(created_at || '').slice(5, 10).replace('-', '/');
  const when = day && ` — ${created_by ? `${created_by} ` : ''}${day} 넣음`;
  return `${label ? `${label}${count} · ` : ''}${won(amount)}원${when}`;
}

function savedList(saved: readonly ExtraLine[], items: readonly ExtraItem[], byLine: boolean): HTMLUListElement {
  const texts = saved.length ? saved.map((line) => savedText(line, items)) : ['아직 없습니다.'];
  return add(
    make('ul', 's-ip-logbox'),
    make('li', 's-ip-logbox-h', byLine ? '이 줄에 이미 넣은 것' : '이 날 이미 넣은 것'),
    ...texts.map((text) => make('li', '', text)),
    make('li', 's-ip-logbox-gap', '새로 넣으면 넣은 사람과 시각이 함께 남습니다.'),
  );
}

export class ExtraForm {
  private readonly item: HTMLSelectElement;
  private readonly qty = numberInput('1');
  private readonly amount = numberInput('');
  private readonly order: HTMLInputElement;
  private readonly memo = textArea('', '예) 현장에서 콘센트 2개 더 달았음');
  private readonly unit = make('span', 's-ip-unit');
  private readonly qtyRow = add(
    make('div', 's-ip-fld'),
    make('div', 's-ip-fld-lb', '개수'),
    add(make('div', 's-ip-fld-row'), stepper(this.qty), this.unit),
  );
  private readonly amountRow = add(
    field('금액 직접 넣기', this.amount, '원'),
    fieldHelp('제품에 따라 금액이 달라 직접 넣습니다. 빼는 금액은 넣을 수 없습니다.'),
  );
  private readonly formula = make('span', 's-ip-amtbox-sub');
  private readonly total = make('span', 's-ip-amtbox-a', '0원');
  /** 함께 시공한 분이 있을 때만 있다. 처음에는 나누기를 골라 둔다. */
  private readonly split: SplitField | null;

  constructor(private readonly items: readonly ExtraItem[], private readonly target: ExtraTarget, worker: string) {
    this.item = itemSelect(items);
    const mates = matesOf(target);
    this.split = mates.length ? new SplitField(mates, worker, 'SPLIT') : null;
    this.order = plainNumberInput(target.order_id || '', '주문 번호');
  }

  draw(body: HTMLElement, saved: readonly ExtraLine[]): void {
    const byLine = !!this.target.order_id;
    const orderRow = field('주문 번호 (선택)', this.order);
    orderRow.hidden = byLine;
    add(
      body,
      field('항목', this.item),
      this.qtyRow,
      add(make('div', 's-ip-amtbox'), make('span', 's-ip-amtbox-l', '금액'), this.formula, this.total),
      this.amountRow,
      orderRow,
      this.split?.row,
      this.split?.note,
      field('메모', this.memo),
      savedList(saved, this.items, byLine),
    );
  }

  private picked(): ExtraItem | undefined {
    return this.item.value === OWN ? undefined : this.items[Number(this.item.value)];
  }

  /** 고른 항목에 맞는 칸만 보이고 금액을 다시 센다. */
  refresh(): void {
    const item = this.picked();
    const byCount = !!item && !item.free_amount;
    this.qtyRow.hidden = !byCount;
    this.amountRow.hidden = byCount;
    this.unit.textContent = byCount ? item.unit || UNIT : '';
    if (byCount) this.showCount(item);
    else this.showAmount();
  }

  private showCount({ unit_price, unit }: ExtraItem): void {
    const qty = readDecimal(this.qty.value);
    this.formula.textContent = `${won(unit_price)}원 × ${isBad(qty) ? '—' : qty}${unit || UNIT}`;
    const total = isBad(qty) ? null : Math.round(Number(unit_price || 0) * Number(qty));
    this.total.textContent = total === null ? '—' : `${won(total)}원`;
    this.split?.tell(total);
  }

  private showAmount(): void {
    this.formula.textContent = '직접 넣은 금액';
    const amount = readWon(this.amount.value);
    this.total.textContent = `${won(amount || 0)}원`;
    this.split?.tell(amount);
  }

  /** 서버에 보낼 값. 틀린 칸이 있으면 까닭을 단 Error 를 던진다. */
  values(): object {
    return { reason: this.memo.value.trim() || null, ...this.orderValues(), ...this.amountValues(), ...(this.split ? { together: this.split.mode } : {}) };
  }

  /** 주문 번호를 바꾸면 품목은 보내지 않는다. */
  private orderValues(): object {
    const orderId = readWon(this.order.value);
    if (Number.isNaN(orderId)) throw new Error('주문 번호는 숫자로 적어 주세요.');
    if (orderId === null) return {};
    const { item_ref, order_id } = this.target;
    return { order_id: orderId, ...(item_ref && orderId === Number(order_id) ? { item_ref } : {}) };
  }

  private amountValues(): object {
    const item = this.picked();
    if (item && !item.free_amount) {
      const qty = readDecimal(this.qty.value);
      if (isBad(qty)) throw new Error('개수를 숫자로 적어 주세요.');
      return { extra_key: item.key, qty, unit_price: item.unit_price };
    }
    const amount = readWon(this.amount.value);
    if (isBad(amount)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
    return { amount, ...(item ? { extra_key: item.key } : {}) };
  }
}
