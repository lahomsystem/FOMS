/** 지사 설정 상자의 조각들이 함께 쓰는 카드 값과 달 다루기. */

import type { FeeSetting, MeasureSetting } from '../../branch/types';

/** 지사 카드 하나가 들고 있는 값. 칸에 적은 것은 저장할 때 화면에서 읽는다. */
export interface BranchCard {
  readonly name: string;
  readonly section: HTMLElement;
  /** 저장돼 있던 거점과 요금. 지우면 줄어든다. 새로 쓰기 시작한 달이 앞에 온다. */
  rules: readonly MeasureSetting[];
  /** 칸에 채운, 보고 있는 달에 쓰는 기준. 아직 없으면 null 이다. */
  readonly latest: MeasureSetting | null;
  /** 월 운영비용. 창에서 바꾸거나 지우면 함께 바뀐다. */
  fees: FeeSetting[];
  /** 금액을 몇 번째 물었는지. 늦게 온 답을 버릴 때 본다. */
  asked: number;
}

/** 카드 자리로 그 카드의 값을 찾는다. */
export const cardsOf = new WeakMap<Element, BranchCard>();

/** 새 달이 앞에 오게 늘어놓는다. */
export function byFrom(a: { from: string }, b: { from: string }): number {
  if (a.from === b.from) return 0;
  return a.from < b.from ? 1 : -1;
}

export function monthText(month: string): string {
  return `${month.slice(0, 4)}년 ${Number(month.slice(5, 7))}월`;
}

export function thisMonth(): string {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
}
