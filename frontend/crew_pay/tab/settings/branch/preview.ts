/** 지사 카드의 "바로 계산해 보기". 금액은 서버만 셈한다. */

import { feesFor } from '../../branch/server';
import type { FeeRow } from '../../branch/server';
import type { MeasureRule } from '../../branch/types';
import { add, make } from '../../dom';
import { textInput } from '../../fields';
import { readDecimal, won } from '../../words';
import type { BranchCard } from './common';
import { isFull, readRule } from './measure';
import type { TypedRule } from './measure';

/** 예로 보일 거리의 위 끝. */
const FARTHEST_KM = 2000;

export function calcPart(): HTMLDivElement {
  const km = textInput('', '예) 96.3');
  km.classList.add('s-ip-set-in', 's-ip-set-km');
  km.inputMode = 'decimal';
  km.setAttribute('data-ipb-km', '1');
  km.setAttribute('aria-label', '계산해 볼 거리');
  const out = make('span', 's-ipb-out');
  out.setAttribute('data-ipb-out', '1');
  out.setAttribute('aria-live', 'polite');
  const grid = make('div', 's-ipb-samples');
  grid.setAttribute('data-ipb-samples', '1');
  const box = make('div', 's-ip-set-calc');
  box.setAttribute('data-ip-calc', '1');
  return add(box, make('h4', '', '바로 계산해 보기'), add(make('div', 's-ip-set-cr'), km, ' km', out), grid);
}

function ruleHelp(rule: TypedRule): string {
  if (!isFull(rule)) return '네 칸을 모두 채우면 셈하는 방법과 예가 나옵니다.';
  const { free_km: free, step_km: step, step_pay: pay } = rule;
  return `${step}km를 다 채워야 한 번 더합니다. ${free + step - 1}km까지는 기본 금액이고, ${free + step}`
    + `km부터 ${won(pay)}원이 더해집니다. 1km가 안 되는 거리는 버립니다.`;
}

/** 금액이 바뀌는 자리의 앞뒤 거리. */
function samples({ free_km: free, step_km: step }: MeasureRule): number[] {
  const kms = [free - 1, free, free + step - 1, free + step, free + 2 * step - 1, free + 2 * step];
  return kms.filter((km, at) => km >= 0 && km <= FARTHEST_KM && kms.indexOf(km) === at);
}

function sample({ km, amount }: FeeRow): HTMLDivElement {
  return add(make('div', 's-ipb-sample'), make('span', '', `${km}km`), make('b', '', won(amount)));
}

/** `typed` 는 계산해 볼 칸에 적은 거리다. 적지 않았으면 빈 글이고, 예만 보인다. */
function show(out: Element, grid: Element, typed: string, rows: readonly FeeRow[]): void {
  if (typed) add(out, `${Math.floor(Number(typed))}km로 보고 `, make('b', 's-ip-set-big', `${won(rows[0]?.amount)}원`));
  grid.textContent = '';
  add(grid, ...rows.slice(typed ? 1 : 0).map(sample));
}

export async function preview(card: BranchCard): Promise<void> {
  const part = <T extends Element = HTMLElement>(mark: string): T => card.section.querySelector<T>(`[${mark}]`) as T;
  const rule = readRule(card.section);
  const out = part('data-ipb-out');
  const grid = part('data-ipb-samples');
  const read = readDecimal(part<HTMLInputElement>('data-ipb-km').value);
  card.asked += 1;
  const mine = card.asked;
  part('data-ipb-help').textContent = ruleHelp(rule);
  out.textContent = '';
  if (!isFull(rule)) {
    grid.textContent = '';
    return;
  }
  const typed = typeof read === 'string' ? read : '';
  // 적은 거리는 글 그대로 보낸다.
  const kms = [...(typed ? [typed] : []), ...samples(rule)] as number[];
  try {
    const rows = await feesFor(rule, kms);
    if (mine === card.asked) show(out, grid, typed, rows);
  } catch (error) {
    if (mine !== card.asked) return;
    out.textContent = (error as Error).message;
    grid.textContent = '';
  }
}
