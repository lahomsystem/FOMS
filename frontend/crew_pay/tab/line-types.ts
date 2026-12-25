/** 내역 한 줄, 가불 한 줄, 한 해의 한 달, 지난달 조정 한 줄의 모양. */

import type { CoWorker, OverrideMode } from './entries/types';

/** 서버의 숫자 칸. 소수는 글로 오기도 하고, 모르는 값은 비어 온다. */
export type Amount = number | string | null | undefined;

/** 하루에 한 일 한 줄. */
export interface DayLine {
  customer_name?: string | null;
  category?: string | null;
  order_id?: number | null;
  item_ref?: string | null;
  item_name?: string | null;
  /** 여럿이 나누기 전의 품목 자수. */
  item_units?: Amount;
  /** 여럿이 나눈 이 사람 몫의 자수. 직접 고치기 전 값이다. */
  share?: Amount;
  /** 이 사람이 한 자수. */
  units?: Amount;
  unit_price?: Amount;
  /** 정하지 못한 금액은 비어 온다. */
  amount?: Amount;
  /** 고치기 전에 자동으로 계산한 금액. */
  auto_amount?: Amount;
  /** 확인이 필요한 까닭. */
  checks?: string[];
  /** 금액을 사람이 고쳤다. */
  overridden?: boolean;
  /** 자수를 사람이 고쳤다. */
  units_overridden?: boolean;
  /** 직접 고친 기록의 번호. 고치지 않았으면 비어 있다. */
  override_entry_id?: number | null;
  override_mode?: OverrideMode | null;
  /** 같은 품목을 함께 시공한 다른 기사님. */
  co_workers?: CoWorker[];
  /** AS 에 가지 않았다. */
  absent?: boolean;
  worker?: string | null;
}

export interface ManualLine extends DayLine {
  units?: Amount;
  work?: Amount;
  freight?: Amount;
  id?: number | null;
  order_id?: number;
  item_name?: string;
  address?: string | null;
  /** 시공비와 운임을 더한 값. */
  total?: Amount;
  record?: EditRecord | null;
}

/** 누가 언제 왜 고쳤는지. */
export interface EditRecord {
  reason?: string | null;
  created_by?: string | null;
  created_at?: string | null;
}

/** 시공비를 미리 준 돈. */
export interface Advance {
  id: number;
  date: string;
  amount?: Amount;
  memo?: string | null;
}

/** 한 해 가운데 한 달. */
export interface YearMonth {
  month: string;
  closed?: boolean;
  construction?: Amount;
  freight?: Amount;
  extras?: Amount;
  total?: Amount;
}

/** 돈을 드린 뒤에 달라져 이 달에 더하거나 빼는 한 줄. */
export interface Adjustment {
  kind: string;
  source_month?: string | null;
  day?: string | null;
  order_id?: number | null;
  item_name?: string | null;
  before?: Amount;
  after?: Amount;
  amount?: Amount;
}
