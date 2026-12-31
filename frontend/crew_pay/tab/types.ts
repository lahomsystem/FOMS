/** 서버가 주는 답의 모양. 화면 조각이 쓰는 칸만 적는다. */

import type { Branch, BranchSetting } from './branch/types';
import type { DayClosed, DayCloseStatus } from './day-close-types';
import type { ExtraLine } from './entries/types';
import type { Adjustment, Advance, Amount, AsLine, ClearedLine, DayEdits, DayLine, ManualLine, PendingLine, RemakeLine, Tax, YearMonth } from './line-types';

export type { Tax } from './line-types';

export type TaxType = 'WITHHOLD_3_3' | 'VAT_10' | 'NONE' | 'UNSET';

/** 하루에 간 현장. 옛 달의 자료에는 글로 들어 있다. */
export type Site = string | number | {
  order_id?: number;
  address?: string;
  name?: string;
  label?: string;
};

/** 한 사람의 하루. */
export interface Day extends DayEdits {
  day: string;
  min_units?: number | string | null;
  sites?: Site[];
  units?: Amount;
  /** 하루 최소 자수까지 채운 자수. */
  units_filled?: Amount;
  freight?: Amount;
  extras_total?: Amount;
  total?: Amount;
  product_amount?: Amount;
  lines?: DayLine[];
  as_lines?: AsLine[];
  /** 자수를 읽지 못해 시공비 줄이 생기지 않은 품목. */
  pending?: PendingLine[];
  remake_lines?: RemakeLine[];
  /** 직접 넣은 줄. */
  manuals?: ManualLine[];
  /** 그날 넣은 추가 금액. */
  extras?: ExtraLine[];
  /** 그날 가장 먼 현장까지의 거리(km). */
  far_km?: Amount;
  /** 하루 최소 자수까지 채운 금액. */
  fill?: Amount;
  /** 고치기 전에 자동으로 계산한 금액. */
  fill_auto?: Amount;
  freight_auto?: Amount;
  /** 직접 고친 기록의 번호. 고치지 않았으면 비어 있다. */
  fill_entry_id?: number | null;
  freight_entry_id?: number | null;
}

/** 한 달에 일한 한 사람. */
export interface Person {
  worker: string;
  worker_key: string;
  pay?: number | null;
  pay_after_advance?: number | null;
  days?: Day[];
  tax_type?: string | null;
  tax?: Tax | null;
  /** 5자 채움과 AS 까지 든 시공비. */
  construction?: Amount;
  freight?: Amount;
  extras?: Amount;
  adjustment?: Amount;
  total?: Amount;
  units_filled?: Amount;
  /** 확인이 필요한 까닭. */
  checks?: string[];
  /** 시공비에서 뺀 품목. */
  cleared?: ClearedLine[];
  checked?: boolean;
  checked_at?: string | null;
  can_check?: boolean;
  /** 확인 끝을 누른 뒤 내용이 바뀌었다. */
  check_stale?: boolean;
  /** 확인한 내용의 지문. 그사이 바뀌었으면 서버가 확인 끝을 거절한다. */
  fingerprint?: string | null;
  paid?: boolean;
  status?: string | null;
  paid_at?: string | null;
  closed_at?: string | null;
  /** 마감할 때 굳힌 명세의 번호. */
  statement_id?: number | null;
  /** 지난달 조정. */
  adjustments?: Adjustment[];
  /** 이 달에 미리 준 돈. */
  advances?: Advance[];
  advance_total?: Amount;
  /** 지난달에서 넘어온 가불. */
  advance_carry_in?: Amount;
  /** 전화번호. 서버가 주지 않는 달도 있고, 칸 이름이 셋 가운데 하나다. */
  phone?: string | null;
  worker_phone?: string | null;
  tel?: string | null;
  /** 지사로 정산하는 분에게만 있다. */
  branch?: Branch | null;
}

/** 한 달 화면의 답. */
export interface Month {
  month?: string;
  closed?: boolean;
  /** 0 이면 단가와 기사님을 아직 한 번도 저장하지 않았다. */
  settings_version?: number;
  people?: Person[];
  summary?: MonthSummary;
  closing?: Closing;
  /** 일 마감한 날. */
  day_closes?: Record<string, DayClosed>;
  /** 날짜로 볼 때만 온다. 시공자나 시공 끝으로 거르면 비어 있다. */
  day_close?: DayCloseStatus | null;
  /** 주문 번호마다 잰 거리. 아직 못 쟀으면 km 가 비어 있다. */
  distances?: Record<string, { km?: Amount }>;
}

/** 한 해에 일한 한 사람. */
export interface YearPerson {
  name: string;
  pay_type?: string | null;
  construction?: Amount;
  freight?: Amount;
  extras?: Amount;
  total?: Amount;
  net?: Amount;
  units_filled?: Amount;
  /** 달마다의 합계. */
  months?: Record<string, Amount>;
}

/** 한 해 화면의 답. */
export interface Year {
  people?: YearPerson[];
  year?: number | string;
  months?: YearMonth[];
  summary?: YearSummary;
}

/** 여러 사람을 더한 한 줄. */
export interface Totals {
  units_filled?: Amount;
  construction?: Amount;
  freight?: Amount;
  extras?: Amount;
  adjustment?: Amount;
  total?: Amount;
  pay?: number | null;
  pay_after_advance?: number | null;
  /** 3.3% 로 뺀 금액. */
  tax?: Amount;
  vat?: Amount;
}

export interface MonthSummary extends Totals {
  /** 확인 필요 건수. */
  checks?: Amount;
  /** 지급 방식마다의 소계. */
  groups?: Partial<Record<TaxType, Totals>>;
}

export interface YearSummary extends Totals {
  net?: Amount;
  checks?: Amount;
}

/** 마감을 막는 까닭. */
export interface Block {
  code: string;
  message?: string;
}

/** 회계팀이 볼 알림. */
export interface Notice {
  code: string;
  worker?: string | null;
  month?: string;
  amount?: number;
  /** 그 달의 마감을 풀 수 있다. */
  reopenable?: boolean;
  message?: string;
}

/** 마감이 어디까지 됐는지. */
export interface Closing {
  people?: number;
  checked?: number;
  paid?: number;
  can_close?: boolean;
  can_reopen?: boolean;
  blocked?: Block[];
  notices?: Notice[];
}

/** 기사님이 보낸 문의. */
export interface Inquiry {
  id: number;
  worker_key: string;
  status: string;
  created_at?: string | null;
  /** 문의한 날짜와 품목. 달 전체를 물었으면 비어 있다. */
  line_ref?: InquiryTarget | null;
  customer_name?: string | null;
  reason_label?: string | null;
  message?: string | null;
  answer?: string | null;
  answered_by_name?: string | null;
  answered_at?: string | null;
}

export type InquiryTarget = Partial<Pick<DayLine, 'order_id' | 'item_ref' | 'item_name'>> & { day?: string | null; amount?: number | null };

/** 줄마다 넣을 수 있는 추가 항목. */
export interface ExtraItem {
  key: string;
  label: string;
  unit_price: number;
  unit?: string;
  /** 금액을 줄에 넣을 때 적는다. */
  free_amount?: boolean;
}

export interface AsItem {
  key: string;
  label: string;
  amount: number;
}

/** 적용 시작일마다 하나씩 있는 단가표. */
export interface PriceVersion {
  effective_date: string;
  min_day_units?: number | null;
  rates?: Record<string, number>;
  extras?: ExtraItem[];
  as_items?: AsItem[];
  freight?: Record<string, number>;
}

export interface CategoryRule {
  contains: string;
  category: string;
}

/** 높이로 분류를 바꾸는 조건. `from` 분류 중 이 높이 이하면 `to` 로 센다. */
export interface HeightRule {
  from: string;
  to: string;
  max_height: number;
}

export interface RegionFreight {
  region: string;
  amount: number;
}

/** 설정에 적힌 기사님 한 분. */
export interface WorkerSetting {
  name: string;
  aliases?: string[];
  tax_type?: TaxType | null;
  user_id?: number | null;
  freight_regions?: RegionFreight[];
  branch?: BranchSetting | null;
}

/** 운임을 재는 기준 주소. */
export interface Origin {
  address?: string;
  lat?: number | null;
  lng?: number | null;
}

export type PhoneLevel = 'off' | 'daily' | 'basic' | 'all';

export interface Settings {
  price_versions?: PriceVersion[];
  category_rules?: CategoryRule[];
  height_rules?: HeightRule[];
  workers?: WorkerSetting[];
  origin?: Origin;
  phone_level?: PhoneLevel;
  office_phone?: string;
  pay_day?: number | null;
}

/** 기사님과 이을 수 있는 시공팀 로그인 계정. */
export interface CrewAccount {
  id: number;
  name: string;
  username: string;
}

/** 설정 화면의 답. 저장한 뒤의 답에는 `accounts` 가 없다. */
export interface SavedSettings {
  version: number;
  settings?: Settings;
  accounts?: CrewAccount[];
}
