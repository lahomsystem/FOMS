/** 서버가 보내는 보류의 모양. */

export interface Owner {
  kind: string;
  id: string | number;
  name: string;
}

export interface Hold {
  scope: 'all' | 'some';
  /** 옛 보류는 빈 글이다. */
  reason: string;
  owner: Owner | null;
  check_date: string;
  /** 언제 보류했는지 모르는 옛 보류는 빈 글이다. */
  held_on: string;
  days: number;
  /** 일부만 보류했을 때 멈춘 제품 이름. */
  items: string[];
  was_construction_date: string;
  memo: string;
}

/** 창 제목 아래에 보일 주문. */
export interface OrderName {
  order_id: number;
  customer_name: string;
  product: string;
}

export interface Reason {
  text: string;
  owner: Owner;
  clears_date: boolean;
}

export interface Item {
  ref: string;
  name: string;
  held: boolean;
  construction_date: string;
}

/** 보류하기 · 더 기다리기 · 보류 풀기 창이 읽는 값. */
export interface OrderHold extends OrderName {
  version: number;
  /** AS 를 처리하는 중이면 AS, 완료한 주문이면 빈 글이다. */
  stage: string;
  stage_name: string;
  stage_team: string;
  hold: Hold | null;
  can_hold: boolean;
  can_change: boolean;
  reasons: Reason[];
  owners: Owner[];
  items: Item[];
  check_date: string;
  construction: { date: string; can_clear: boolean; why_not_clear: string; can_set: boolean };
}

/** 넘기려다 멈춘 주문. */
export interface HeldOrder extends OrderName {
  stage: string;
  hold: Hold;
  can_release: boolean;
}

export interface Question extends HeldOrder {
  next_stage: string;
  next_stage_name: string;
  completes: boolean;
}

/** 보류한 채 넘길지, 풀고 넘길지. */
export type Choice = 'keep' | 'release';
