/** 카드를 그릴 때 함께 넘기는 것. */

import type { Basis, Model, SortKey, TrendMode } from './model';
import type { Tip } from './tooltip';

export interface Choices { sort: SortKey; ch: Basis; se: Basis; tr: TrendMode }

/** 사용자가 고른 것. 다시 받아 와도 그대로 남는다. */
export interface View {
  choices: Choices;
  freeScale: boolean;
  open: Set<string>;
}

export interface Frame { root: HTMLElement; model: Model; view: View; tip: Tip }

export function wordOf(basis: Basis): string {
  return basis === 'actual' ? '실제' : '예상';
}
