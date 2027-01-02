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
  /** 자수를 고친 품목의 나누기 전 자수와 나눈 사람 수. */
  shared_units?: number;
  shared_people?: number;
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
  tick?: Tick | null;
  tick_stale?: StaleTick | null;
  /** 이 주문에서 다시 갈 날을 아직 잡지 않은 재시공. */
  remake_open?: RemakeOrder[];
  address?: string | null;
  /** AS 일정표에 적힌 기사님 칸. */
  slot_worker?: string | null;
  /** 유상 AS 로 고객에게 받는 금액. */
  customer_amount?: Amount;
  /** 이 품목만 시공자를 따로 정했다. */
  workers_picked?: boolean;
  worker_pick_entry_id?: number | null;
  worker_pick_record?: EditRecord | null;
  /** 이 품목만 분류를 따로 정했다. */
  category_picked?: boolean;
  category_pick_entry_id?: number | null;
  category_pick_record?: EditRecord | null;
  /** 시공을 마쳤다. */
  done?: boolean;
  /** 지방 단가로 계산했다. */
  regional?: boolean;
  /** 외주 기사님과 함께 시공했다. */
  with_outsource?: boolean;
  /** 시공자 칸에 적힌 이름을 둘로 나누어 읽었다. */
  name_split?: boolean;
  price_label?: string | null;
  /** 재시공이라 단가의 절반만 준다. */
  remake_half?: boolean;
  override_record?: EditRecord | null;
  total?: Amount;
}

/** 시공자를 지워 시공비에서 뺀 품목. */
export interface ClearedLine {
  day: string;
  customer_name?: string | null;
  item_name?: string | null;
  /** 원래 맡았던 기사님. */
  workers?: string[];
  record?: EditRecord | null;
  entry_id?: number | null;
}

/** 하루의 채움과 운임을 정하지 못했거나 직접 고친 자취. */
export interface DayEdits {
  /** 아직 정하지 못했다. 까닭이 글로 오기도 한다. */
  fill_held?: boolean | string;
  fill_overridden?: boolean;
  fill_override_record?: EditRecord | null;
  freight_held?: boolean | string;
  freight_overridden?: boolean;
  freight_override_record?: EditRecord | null;
  /** 운임을 거리 대신 지역으로 정했을 때의 지역 이름. */
  freight_region?: string | null;
  /** 같은 집을 함께 시공해 운임도 같이 고칠 분들. */
  freight_with?: CoWorker[];
  /** 같은 집을 함께 시공했지만 그날 간 집이 달라 운임을 따로 계산하는 분들. */
  freight_apart?: string[];
}

/** 한 사람이 한 체크. */
export interface TickMark {
  by?: string | null;
  at?: string | null;
  /** 체크한 사람의 색 번호. */
  color?: number | null;
  /** 지금 보는 사람이 체크했다. */
  mine?: boolean;
}

/** 회계팀이 줄을 보고 남긴 체크. 처음 체크한 사람의 것이다. */
export interface Tick extends TickMark {
  id: number;
  /** 두 번째로 체크한 사람. */
  second?: TickMark | null;
  /** 두 사람이 모두 체크해 줄이 잠겼다. */
  done?: boolean;
}

/** 체크한 뒤 줄이 고쳐져 저절로 풀린 체크. 고친 사람과 시각, 고친 것이 적혀 있다. */
export interface StaleTick {
  id: number;
  by?: string | null;
  at?: string | null;
  what?: string | null;
}

/** AS 방문 한 줄. */
export interface AsLine extends DayLine {
  order_id?: number;
  entry_id?: number | null;
  /** 어느 AS 건인지. */
  cycle_id?: string | null;
  billing?: string | null;
  /** 유상 AS 에서 고객이 내는 금액. */
  customer_amount?: Amount;
  confirmed?: boolean;
  /** 월급을 받는 기사님이라 방문비가 없다. */
  salaried?: boolean;
  /** 시공 잘못으로 표시한 AS 건이다. */
  installer_fault?: boolean;
  /** 잘못 시공한 기사님이 직접 다시 갔다. */
  fault_own?: boolean;
  as_content?: string | null;
  /** 일정표에 적힌 기사님. */
  slot_worker?: string | null;
  record?: EditRecord | null;
}

/** 자수를 읽지 못한 품목. */
export interface PendingLine {
  order_id: number;
  item_ref: string;
  item_name?: string | null;
  customer_name?: string | null;
  address?: string | null;
}

/** 주문 하나에서 다시 만드는 것. */
export interface RemakeOrder {
  /** 다시 만드는 품목. 비어 있으면 주문의 모든 품목이다. */
  refs?: string[];
  items?: (string | null)[];
}

/** 재시공하러 다시 간 한 줄. */
export interface RemakeLine extends RemakeOrder {
  order_id: number;
  cycle_id: string;
  day: string;
  worker?: string | null;
  /** 금액을 받는 기사님. 여럿이 갔으면 첫 사람이다. */
  payer?: string | null;
  amount?: Amount;
  /** 금액을 정했다. */
  decided?: boolean;
  reason?: string | null;
  first_day?: string | null;
  first_workers?: string[];
  customer_name?: string | null;
  address?: string | null;
}

/** 내역 표에 그릴 한 줄. */
export type DetailRow =
  | { kind: 'line'; line: DayLine }
  | { kind: 'as'; line: AsLine }
  | { kind: 'pending'; line: PendingLine }
  /** `total` 은 합계 칸에 보일 금액이다. 아직 정하지 않았거나 다른 줄에서 정하면 비운다. */
  | { kind: 'remake'; line: RemakeLine & { total: Amount } };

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

export interface Tax {
  tax_income?: Amount;
  tax_local?: Amount;
  income?: Amount;
  local?: Amount;
  vat?: Amount;
}
