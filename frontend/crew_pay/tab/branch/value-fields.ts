/** 실측비를 고치고 더하는 창이 함께 쓰는 거리 · 금액 칸. */

import { add, make } from '../dom';
import { checkedIn, field, numberInput, textArea, textInput } from '../fields';
import type { Person } from '../types';
import { readDecimal, readWon, won } from '../words';
import { feesFor } from './server';
import type { Measure, MeasureMode, MeasureRule } from './types';

const MODES: readonly (readonly [MeasureMode, string])[] = [
  ['km', '거리 고치기'], ['amt', '금액 직접 넣기'], ['off', '이 집은 주지 않기 (0원)'],
];
const WAIT_MS = 300;
let groupCount = 0;

/** 하나만 고르는 단추 묶음. 고른 값은 `checkedIn` 으로 읽는다. */
export function choices(list: readonly (readonly [string, string])[], chosen: string): HTMLDivElement {
  groupCount += 1;
  const name = `foms-settle-ipb-${groupCount}`;
  const box = make('div', 's-ip-modes');
  box.setAttribute('role', 'radiogroup');
  return add(box, ...list.map(([value, text]) => {
    const input = make('input');
    input.type = 'radio';
    input.name = name;
    input.value = value;
    input.checked = value === chosen;
    return add(make('label', 's-ip-mode'), input, text);
  }));
}

/** 까닭 칸. 비어 있으면 저장을 막는다. */
export function reasonField(placeholder: string, value: string | null | undefined = '') {
  const box = textArea(value, placeholder);
  return {
    node: field('고친 까닭 (꼭 적어 주세요)', box),
    check: (): string => box.value.trim() ? '' : '까닭을 적어 주세요.',
    text: (): string => box.value.trim(),
  };
}

export function moneyIn(box: HTMLInputElement, what: string): number {
  const amount = readWon(box.value);
  if (amount === null || Number.isNaN(amount)) throw new Error(`${what} 금액을 0 이상의 숫자로 적어 주세요.`);
  return amount;
}

function kmIn(box: HTMLInputElement): string | number {
  const km = readDecimal(box.value);
  if (km === null || Number.isNaN(km)) throw new Error('거리를 23.4처럼 숫자로 적어 주세요.');
  return km;
}

/** 거리를 적으면 잠시 뒤에 금액을 물어 보인다. 늦게 온 답은 버린다. */
function previewer(rule: MeasureRule | null | undefined, box: HTMLInputElement, out: HTMLElement): () => Promise<void> {
  let asked = 0;
  return async () => {
    const km = readDecimal(box.value);
    asked += 1;
    const mine = asked;
    if (km === null || Number.isNaN(km)) {
      out.textContent = '';
      return;
    }
    const text = await feesFor(rule as MeasureRule, [km as number])
      .then(([row]) => `이 거리면 실측비는 ${won(row?.amount)}원입니다.`, (error: Error) => error.message);
    if (mine === asked) out.textContent = text;
  };
}

export interface ValueFields {
  nodes: HTMLElement[];
  /** 저장할 값. 칸이 틀렸으면 안내 글을 단 Error 를 던진다. */
  read(): object;
}

/** 요금을 정하지 않은 지사는 거리로 셈할 수 없어 금액만 받는다. */
export function valueFields({ branch }: Person, { mode, km, amount }: Partial<Measure>): ValueFields {
  const rule = branch?.rule;
  const pick = choices(rule ? MODES : MODES.slice(1), mode || (rule ? 'km' : 'amt'));
  const kmInput = textInput(km, '예) 23.4');
  const amountInput = numberInput(amount, '원');
  const hint = make('p', 's-ip-hint');
  kmInput.inputMode = 'decimal';
  hint.setAttribute('aria-live', 'polite');
  const kmBox = add(make('div'), field('거리 (km)', kmInput), hint);
  const amountBox = field('금액', amountInput, '원');
  const preview = previewer(rule, kmInput, hint);
  const showChosen = (): void => {
    kmBox.hidden = checkedIn(pick) !== 'km';
    amountBox.hidden = checkedIn(pick) !== 'amt';
  };
  let timer = 0;
  pick.addEventListener('change', showChosen);
  kmInput.addEventListener('input', () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => { void preview(); }, WAIT_MS);
  });
  showChosen();
  if (rule && kmInput.value) void preview();
  return {
    nodes: [pick, kmBox, amountBox],
    read: () => {
      const chosen = checkedIn(pick);
      if (chosen === 'km') return { mode: chosen, km: kmIn(kmInput) };
      return chosen === 'amt' ? { mode: chosen, amount: moneyIn(amountInput, '실측비') } : { mode: chosen };
    },
  };
}
