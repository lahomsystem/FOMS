/** 네이버 정산 탭이 서버에서 받는 답의 모양. 금액은 원이고, 뺀 금액은 음수로 온다. */

export type Amount = number | null | undefined;

/** 서버가 받는 장부 종류. */
export type LedgerKind = 'case' | 'commission' | 'vat_case';

export interface SyncStatus {
  last_run_at?: string | null;
  last_ok_at?: string | null;
  status?: string | null;
  coverage_from?: string | null;
  coverage_to?: string | null;
  rolling_days?: number | null;
  final_before?: string | null;
  vat_available_to?: string | null;
  /** 자료가 새로 들어올 때마다 바뀌는 표시. */
  rev?: string | number | null;
  stale?: boolean;
  /** 한 번도 동기화하지 않았다. 이때의 숫자는 0 이 아니라 모르는 값이다. */
  never?: boolean;
  failed?: boolean;
  stale_after_hours?: number | null;
  last_error?: string | null;
}

export interface AgingBucket {
  count: number;
  amount: Amount;
}

export interface KpiAmounts {
  settled_amount?: Amount;
  expected_amount?: Amount;
  commission_total?: Amount;
  holdback_amount?: Amount;
}

export interface Kpi extends KpiAmounts {
  expected_account_amount?: Amount;
  expected_charge_amount?: Amount;
  expected_unassigned_amount?: Amount;
  commission_rate?: number | null;
  match_rate?: number | null;
  case_count?: number;
  unmatched_count?: number;
  unmatched_amount?: Amount;
  unmatched_settled_amount?: Amount;
  unmatched_pending_count?: number;
  unmatched_unlinked_count?: number;
  unmatched_aging?: Partial<Record<'lt30' | 'd30_59' | 'd60_89' | 'd90_plus' | 'future', AgingBucket>>;
  prev?: KpiAmounts;
}

/** 막대 하나. 날마다 볼 때는 하루, 주 · 월로 볼 때는 그 묶음의 첫날이 `date` 다. */
export interface DailyBucket {
  date: string;
  completed: boolean;
  normal?: Amount;
  quick?: Amount;
  deduction_restore?: Amount;
  settle_amount?: Amount;
  commission?: Amount;
  pay_settle?: Amount;
  holdback?: Amount;
  settled_amount?: Amount;
  expected_amount?: Amount;
}

export interface WaterfallStep {
  key: string;
  label: string;
  amount: Amount;
}

export interface Deposit {
  method?: string | null;
  method_label?: string | null;
  bank_type?: string | null;
  bank_label?: string | null;
  depositor_name?: string | null;
  account_no_masked?: string | null;
  amount: Amount;
  count: number;
}

export interface HoldAmounts {
  pay_holdback?: Amount;
  settlement_limit?: Amount;
  amount?: Amount;
}

/** 잡힌 금액(음수) · 풀린 금액(양수) · 둘을 더한 금액. */
export interface HoldSides {
  held: HoldAmounts;
  released: HoldAmounts;
  net: HoldAmounts;
}

export interface Holdback {
  rows: Row[];
  count: number;
  total: HoldAmounts;
  window: HoldSides;
  /** 고른 기간과 상관없이 지금까지 쌓인 잔액. */
  balance?: HoldSides & { since?: string | null; until?: string | null };
}

export interface CommissionShare {
  type?: string | null;
  label?: string | null;
  amount: Amount;
  share?: number | null;
}

export interface Commission {
  by_type?: CommissionShare[];
  total?: Amount;
  max_interlock?: { amount?: Amount; cap?: Amount };
}

export interface Vat {
  available_to?: string | null;
  rows?: Row[];
  total?: Record<string, Amount>;
  final?: boolean;
}

/** 표 한 줄. 칸 이름으로 값을 꺼낸다. */
export type Row = Record<string, unknown>;

export interface Pagination {
  page: number;
  pages: number;
  total: number;
}

export interface Ledger {
  kind: LedgerKind;
  rows: Row[];
  /** 고른 기간 전체를 날짜별로 더한 값. 이 쪽에 없는 날도 들어 있다. */
  groups: { date: string | null; count: number; amount: Amount }[];
  pagination: Pagination;
  totals?: { count: number; amount: Amount; amount_label: string };
  axis: {
    /** 표에 실제로 걸린 날짜. 고른 날짜가 이 장부에 없으면 서버가 다른 것으로 바꾼다. */
    basis: string;
    label: string;
    supported: boolean;
    excluded: number;
    shifted_out: number;
  };
}

export interface SettlementException {
  kind?: string | null;
  label?: string | null;
  date?: string | null;
  amount: Amount;
  age_days?: number | null;
  action_url?: string | null;
}

export interface Dashboard {
  basis: string;
  range: { from: string; to: string; prev?: { from?: string; to?: string } };
  granularity: string;
  sync: SyncStatus;
  kpi: Kpi;
  daily: DailyBucket[];
  daily_prev: DailyBucket[];
  waterfall: WaterfallStep[];
  deposit_channels: Deposit[];
  reconcile: { daily_total?: Amount; case_total?: Amount; diff?: Amount };
  holdback: Holdback;
  commission: Commission;
  vat: Vat;
  exceptions: SettlementException[];
  /** 표에 다 싣지 못한 것까지 센 수. */
  exception_totals?: { total?: number };
  exception_cap?: number;
  ledger: Ledger;
}

/** 요약 탭의 띠 한 줄. */
export interface StripAnswer {
  channel?: string;
  basis_label?: string;
  sync: SyncStatus;
  strip?: {
    settled_amount?: Amount;
    expected_amount?: Amount;
    exception_count?: number;
    tab_key?: string;
  };
}

/** 가장 최근 동기화가 어디까지 왔는지. */
export interface SyncRun {
  run_id: number;
  status: string;
  error?: string | null;
  elapsed_seconds?: number;
  progress?: {
    phase?: string;
    total_days?: number;
    done_days?: number;
    percent?: number;
    current_date?: string | null;
  } | null;
}
