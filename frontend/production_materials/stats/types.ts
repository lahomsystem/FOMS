/** 자재 통계 답의 꼴. */

export interface Period {
  kind: string;
  month: number;
  label: string;
}

interface Coverage {
  total: number;
  done: number;
  /** 생산을 마친 주문이 없으면 비어 있다. */
  pct: number | null;
}

interface MaterialTotal {
  name: string;
  unit: string;
  total: number;
  change_pct: number | null;
}

export interface Family {
  name: string;
  sheets: number;
  /** 자재 번호마다 도면 한 장에 쓴 양. */
  per_sheet: Record<string, number>;
  etc: number;
  per_meter: number | null;
  over: number | null;
}

export interface HeavyOrder {
  order_id: number;
  url: string;
  customer: string;
  family: string;
  drawing_no: number | string | null;
  total: number;
  avg: number;
  diff_pct: number;
  by: string;
}

export interface ModelUse {
  pill: string;
  pill_kind: string;
  pill_class: string;
  model: string;
  qty: number;
  unit: string;
  show_unit: boolean;
}

export interface Stats {
  period: Period;
  coverage: Coverage;
  kpis: MaterialTotal[];
  etc: { total: number; unit: string; names: string[] };
  over_count: number;
  pinned: { id: number; name: string }[];
  families: Family[];
  over: HeavyOrder[];
  models: ModelUse[];
}

/** 서버가 미리 셈해 둔 기간. */
export interface Presets {
  week?: Days;
  month?: Days;
  last?: Days;
  today?: string;
}

export interface Days {
  from?: string;
  to?: string;
}
