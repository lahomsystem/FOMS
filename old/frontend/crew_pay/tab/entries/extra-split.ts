/** 함께 시공한 분과 추가 금액을 나누는 칸. 사람은 서버가 다시 찾고, 저장할 몫도 서버가 계산한다. */

import { add, make } from '../dom';
import { checkedIn, field, fieldHelp, radio } from '../fields';
import type { DayLine } from '../line-types';
import { won } from '../words';

/** 모두 똑같이 나눌지, 이 사람만 넣을지. 아직 고르지 않았으면 빈 글이다. */
export type SplitMode = 'SPLIT' | 'ONE' | '';

/** 그 품목을 함께 시공한 다른 분들. 품목 줄이 아니면 없다. */
export function matesOf({ item_ref, co_workers }: Pick<DayLine, 'item_ref' | 'co_workers'>): string[] {
  return item_ref && Array.isArray(co_workers) ? co_workers.map(({ worker }) => worker) : [];
}

export const isMoney = (value: number | null): value is number => value !== null && !Number.isNaN(value);

export class SplitField {
  private readonly people: number;
  private readonly box: HTMLDivElement;
  readonly row: HTMLDivElement;
  readonly note = fieldHelp();

  constructor(mates: readonly string[], private readonly worker: string, picked: SplitMode) {
    this.people = mates.length + 1;
    this.box = add(make('div', 's-ip-modes'),
      radio('ip-ex-together', 'SPLIT', `${this.people}명이 똑같이 나누기`, picked === 'SPLIT'),
      radio('ip-ex-together', 'ONE', '이 사람만', picked === 'ONE'));
    this.row = field(`같이 시공한 ${mates.join(', ')} 님과`, this.box);
  }

  get mode(): SplitMode {
    return checkedIn(this.box) as SplitMode;
  }

  /** 고른 대로 한 사람에 얼마가 드는지 알린다. */
  tell(amount: number | null): void {
    this.note.textContent = isMoney(amount) ? this.noteOf(amount) : '';
  }

  private noteOf(amount: number): string {
    if (this.mode === 'SPLIT') return `한 사람에 ${won(Math.round(amount / this.people))}원씩 들어갑니다. 넣은 뒤에 한 사람씩 고칠 수 있습니다.`;
    return this.mode ? `${this.worker} 님에게만 ${won(amount)}원이 들어갑니다.` : '';
  }
}
