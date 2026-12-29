/** 보류 창 여럿이 함께 쓰는 칸. */
import { html, NOTHING, type Html } from '../../shell/html';
import type { Item, OrderHold } from '../lib/types';
import { daysFromToday, daysUntil, shortDay } from '../lib/words';

const QUICK: readonly (readonly [string, number])[] = [['내일', 1], ['3일 뒤', 3], ['1주 뒤', 7], ['2주 뒤', 14]];
const PICK = 'pick';

export function field<T extends HTMLElement>(box: Element, id: string): T | null {
  return box.querySelector<T>(`#${id}`);
}

export const valueOf = (box: Element, id: string): string => field<HTMLInputElement>(box, id)?.value.trim() ?? '';

export function aboutOrder({ customer_name: name, order_id: id, product }: { customer_name: string; order_id: number; product: string }): string {
  return `${name} #${id} ${product}`.trim();
}

export function options(list: readonly (readonly [string, string])[], selected: string): Html {
  return html`${list.map(([value, text]) => (value === selected
    ? html`<option value="${value}" selected>${text}</option>` : html`<option value="${value}">${text}</option>`))}`;
}

export function line(id: string, label: string, control: Html): Html {
  return html`<div class="hd-l"><label for="${id}">${label}</label>${control}</div>`;
}

/** 다시 확인할 날. '날짜 고르기'를 고르면 날짜 칸이 나온다. */
export function checkDay(selected: string): Html {
  const quick = QUICK.map(([text, days]) => [daysFromToday(days), `${text} ${shortDay(daysFromToday(days))}`] as const);
  return html`${line('hd-chk', '다시 확인할 날', html`<select id="hd-chk">${options([...quick, [PICK, '날짜 고르기']], selected)}</select>`)}
    <div class="hd-l" id="hd-pick" hidden><label for="hd-day">날짜</label><input type="date" id="hd-day" min="${daysFromToday(1)}"></div>`;
}

/** 고른 날. 아직 안 골랐거나 내일보다 앞이면 빈 글이다. 날짜 칸을 보일지도 여기서 맞춘다. */
export function readCheckDay(box: Element): string {
  const isPicking = valueOf(box, 'hd-chk') === PICK;
  const row = field(box, 'hd-pick');
  if (row) row.hidden = !isPicking;
  const day = valueOf(box, isPicking ? 'hd-day' : 'hd-chk');
  return day && daysUntil(day) > 0 ? day : '';
}

export function memo(value: string): Html {
  return line('hd-memo', '메모', html`<input type="text" id="hd-memo" maxlength="100" value="${value}" placeholder="없어도 됩니다">`);
}

/** 제품 고르기. 제품이 둘 이상일 때만 그린다. */
export function picks(label: string, items: readonly Item[], ticked: (item: Item) => boolean): Html {
  if (items.length < 2) return NOTHING;
  const box = (item: Item): Html => html`<label class="hd-p"><input type="checkbox" name="hd-p" value="${item.ref}"${ticked(item) ? html` checked` : NOTHING}>${item.name}</label>`;
  return html`<fieldset class="hd-l hd-ps"><legend>${label}</legend><div>${items.map(box)}</div></fieldset>`;
}

/** 고른 제품. 고르는 칸이 없으면 `all` 그대로다. */
export function readPicks(box: Element, all: readonly Item[]): Item[] {
  if (!box.querySelector('.hd-ps')) return [...all];
  const refs = new Set([...box.querySelectorAll<HTMLInputElement>('[name="hd-p"]:checked')].map((tick) => tick.value));
  return all.filter((item) => refs.has(item.ref));
}

export const namesOf = (items: readonly Item[]): string => items.map((item) => item.name).join(', ');

export const heldItems = (order: OrderHold): Item[] => order.items.filter((item) => item.held);

export function allow(box: Element, isReady: boolean): void {
  const button = box.querySelector<HTMLButtonElement>('[data-press="ok"]');
  if (button) button.disabled = !isReady;
}
