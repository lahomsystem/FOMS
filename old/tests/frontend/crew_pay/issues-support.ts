/** 확인 필요 화면 시험의 도우미. 옛 화면과 새 화면을 차례로 열어 같은 일을 시키고 견준다. 이름과 주소는 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import type { Reply } from '../support/server';
import { answer, SETTINGS_API } from './settings-support';
import { MONTH_API, good, monthData } from './support';
import type { Opened, Setup } from './support';
import { day, expectSame, person } from './table-support';
import type { Same } from './table-support';

export const ISSUES_API = '/api/installer-pay/issues';
export const ENTRIES_API = '/api/installer-pay/entries';
export const CHECKS_BUTTON = '[data-settlement-ip-checks]';
export const BOX = '[data-settlement-ip-issues]';
const DIALOG = '[data-settlement-ip-dbackdrop]';

export interface KindData { code: string; reason: string; items: object[]; [name: string]: unknown }

export function issue(extra: object = {}): object {
  return {
    day: '2026-11-05', worker: '가나다', order_id: 901, order_no: '1105-1', item_ref: 'p1', item_name: '붙박이장 3자', item_units: 3,
    entry_id: null, customer_name: '손님한', address: '가상시 시험로 9', ...extra,
  };
}

export function kind(code: string, items: object[] = [issue()], extra: object = {}): KindData {
  return { code, reason: `${code} 까닭`, count: items.length, left_out: 'LINE', how: `${code} 푸는 법`, items, ...extra };
}

/** 확인할 것이 걸린 달. 현장 · 품목 줄 · AS 줄이 있다. */
export function busyMonth(extra: object = {}): object {
  const line = { order_id: 901, item_ref: 'p1', item_name: '붙박이장 3자', units: 3, rate: 45000, amount: 135000, customer_name: '손님한', address: '가상시 시험로 9' };
  return monthData({
    distances: { 901: { km: 12 }, 902: { km: null } },
    people: [
      person('가나다', {
        days: [day('2026-11-05', {
          sites: [{ order_id: 901, address: '가상시 시험로 9' }, { order_id: 902, address: '가상시 시험로 10' }, 903],
          lines: [line, { ...line, item_ref: 'p2', item_name: '하프장', customer_name: null, address: null }],
          as_lines: [{ order_id: 911, slot_worker: '라마바', customer_name: '손님두', customer_amount: 50000, address: '가상시 시험로 11' }],
        })],
      }),
      person('라마바', { days: [day('2026-11-05', { sites: [{ order_id: 901, address: '가상시 시험로 9' }] })] }),
    ],
    ...extra,
  });
}

/** 목록에 `kinds` 가 있는 달을 여는 준비. */
export function withKinds(kinds: () => unknown[], replies: () => Record<string, Reply> = () => ({}), month: () => object = busyMonth): () => Setup {
  return () => ({
    replies: {
      [`GET ${MONTH_API}`]: () => good(month()),
      [`GET ${ISSUES_API}`]: () => good({ month: '2026-11', kinds: kinds() }),
      [`GET ${SETTINGS_API}`]: answer(),
      [`POST ${ENTRIES_API}`]: () => good({ id: 1 }),
      ...replies(),
    },
  });
}

/** 옛 단추 하나는 클래스 끝에 빈칸이 있다. 보이는 것은 같으니 지우고 견준다. */
function tidy(root: HTMLElement): void {
  for (const node of root.querySelectorAll<HTMLElement>('[class$=" "]')) node.className = node.className.trim();
  // 옛 설정 창이 어느 칸을 켰는지 적어 둔 표시.
  for (const mark of ['data-ip-bound', 'data-ip-fr-bound', 'data-ip-ex-bound']) root.querySelector(`[${mark}]`)?.removeAttribute(mark);
}

/** 태그에는 남지 않는 값과 잠금까지, 지금 보이는 것. */
export function look(root: HTMLElement): object {
  tidy(root);
  const partOf = (selector: string): object => {
    const part = need(root, selector);
    const fields = [...part.querySelectorAll<HTMLInputElement>('input, select, textarea, button')];
    return {
      html: part.outerHTML.replace(/ class=""/g, '').replace(/foms-settle-ip-f\d+/g, 'field').split(/(?=<(?!\/))/),
      fields: fields.map(({ type, value, checked, disabled, hidden, title }) => [type, value, !!checked, disabled, hidden, title]),
    };
  };
  const focus = document.activeElement;
  return { box: partOf(BOX), dialog: partOf(DIALOG), rootClass: root.className, focus: `${focus?.className} ${focus?.textContent?.slice(0, 30)}` };
}

/** 화면이 스스로 내려간 카드를 적는다. */
export function watchScroll(): string[] {
  const seen: string[] = [];
  const kept = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function (this: HTMLElement, option) {
    seen.push(`${this.dataset.code} ${this.dataset.order} ${this.dataset.item} ${JSON.stringify(option)}`);
  };
  onTestFinished(() => { Element.prototype.scrollIntoView = kept; });
  return seen;
}

function buttonOf(root: HTMLElement, text: string, at: number): HTMLButtonElement {
  const button = [...need(root, BOX).querySelectorAll('button')].filter((one) => one.textContent?.includes(text))[at];
  if (!button) throw new Error(`확인 필요 화면에 '${text}' 단추가 ${at + 1}개 없습니다.`);
  return button;
}

/** 글이 든 단추를 누르고 답을 다 받을 때까지 기다린다. `times` 는 이어서 누르는 횟수다. */
export async function click(root: HTMLElement, text: string, { at = 0, times = 1 } = {}): Promise<void> {
  const button = buttonOf(root, text, at);
  for (let turn = 0; turn < times; turn += 1) button.click();
  await calm();
}

export async function calm(): Promise<void> {
  for (let turn = 0; turn < 4; turn += 1) await settled();
}

/** 카드의 칸에 적거나 고른다. `label` 은 칸의 aria-label 이다. */
export function fill(root: HTMLElement, label: string, value: string): void {
  const field = need<HTMLInputElement>(root, `${BOX} [aria-label="${label}"]`);
  field.value = value;
  for (const name of ['input', 'change']) field.dispatchEvent(new Event(name, { bubbles: true }));
}

export function tick(root: HTMLElement, value: string): void {
  const box = need<HTMLInputElement>(root, `${BOX} input[type=checkbox][value="${value}"]`);
  box.checked = !box.checked;
  box.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 확인 필요를 연 다음 `act` 를 시킨다. 처음 모습, `act` 가 돌려준 것, 끝 모습을 모두 견준다. */
export async function issuesSame(setup: () => Setup, act: (opened: Opened) => Promise<unknown> | void = () => undefined): Promise<Same> {
  vi.setConfig({ testTimeout: 30_000 });
  return expectSame(setup, async (opened) => {
    await press(opened.root, CHECKS_BUTTON);
    await calm();
    const first = look(opened.root);
    const seen = await act(opened);
    await calm();
    return { first, seen, last: look(opened.root) };
  });
}

/** 넣은 기록들의 몸. */
export const sentTo = (same: Same, path: string, method = 'POST'): unknown[] =>
  same.requests.filter((sent) => sent.method === method && sent.path === path).map(({ body }) => body);

/** 새 화면의 끝 모습에서 확인 필요 자리의 글. */
export function endText(same: Same): string {
  const { last } = same.seen as { last: { box: { html: string[] } } };
  const box = document.createElement('div');
  box.innerHTML = last.box.html.join('');
  return box.textContent ?? '';
}
