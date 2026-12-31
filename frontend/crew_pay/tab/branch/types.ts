/** 지사(협력사)의 실측비와 운영비용. 서버가 주는 답의 모양이고, 화면 조각이 쓰는 칸만 적는다. */

import type { Amount, EditRecord } from '../line-types';
import type { Origin } from '../types';

/** 실측비 요금 네 칸. */
export interface MeasureRule {
  /** 이 거리 미만은 기본 금액만 준다. */
  free_km: number;
  base: number;
  /** 그다음 몇 km 를 채울 때마다 더할지. */
  step_km: number;
  step_pay: number;
}

/** km 는 거리를 고침, amt 는 금액을 직접 넣음, off 는 주지 않음. */
export type MeasureMode = 'km' | 'amt' | 'off';

export interface Measure {
  day: string;
  order_id: number;
  customer_name?: string | null;
  address?: string | null;
  km?: number | null;
  amount?: number | null;
  /** 기본 금액 위에 더한 금액. */
  step?: number | null;
  auto_amount?: number | null;
  auto_km?: number | null;
  status: 'ok' | 'before' | 'no_origin' | 'no_distance' | 'moved';
  mode?: MeasureMode | null;
  added?: boolean;
  distance_reason?: string | null;
  cancelled?: boolean;
  trashed?: boolean;
  /** 같은 날 같은 주소로 주문이 둘 이상이다. */
  same_house?: boolean;
  /** 한 주문에 실측일이 둘 이상이다. */
  same_order?: boolean;
  entry_id?: number | null;
  record?: EditRecord | null;
}

export interface MonthlyFee {
  amount: number;
  /** 이 달만 고쳤을 때의 기록 번호. */
  entry_id?: number | null;
  record?: EditRecord | null;
  reason?: string | null;
}

/** 지사로 정산하는 분에게만 붙는 칸. */
export interface Branch {
  origin_state: 'ok' | 'empty' | 'unlocated' | '';
  rule?: MeasureRule | null;
  measures?: Measure[];
  measure_total?: Amount;
  monthly?: MonthlyFee | null;
  monthly_total?: Amount;
  /** 실측비와 운영비용을 뺀 시공 · AS 금액. */
  install_total?: Amount;
  notes?: string[];
  /** 세후로 나눈 금액. 지급 방식이 세금계산서일 때만 온다. */
  after_tax?: Partial<Record<'construction' | 'extras' | 'freight' | 'adjustment', Amount>> | null;
}

/** 적용 시작 달마다 하나씩 있는 거점과 요금. */
export interface MeasureSetting extends MeasureRule {
  from: string;
  origin?: Origin;
}

export interface FeeSetting {
  from: string;
  amount: number;
  reason?: string;
}

/** 설정에 적힌 지사 한 곳. */
export interface BranchSetting {
  measure?: MeasureSetting[];
  monthly_fee?: FeeSetting[];
}
