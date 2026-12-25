/** 서버가 주는 답의 모양. 화면 조각이 쓰는 칸만 적는다. */

export type TaxType = 'WITHHOLD_3_3' | 'VAT_10' | 'NONE' | 'UNSET';

/** 하루에 간 현장. 옛 달의 자료에는 글로 들어 있다. */
export type Site = string | number | {
  order_id?: number;
  address?: string;
  name?: string;
  label?: string;
};

/** 한 사람의 하루. */
export interface Day {
  day: string;
  min_units?: number | string | null;
  sites?: Site[];
  units?: Amount;
  /** 하루 최소 자수까지 채운 자수. */
  units_filled?: Amount;
  freight?: Amount;
  extras_total?: Amount;
  total?: Amount;
  lines?: DayLine[];
  as_lines?: DayLine[];
  /** 직접 넣은 줄. */
  manuals?: ManualLine[];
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
  checked?: boolean;
  can_check?: boolean;
  /** 확인 끝을 누른 뒤 내용이 바뀌었다. */
  check_stale?: boolean;
  /** 확인한 내용의 지문. 그사이 바뀌었으면 서버가 확인 끝을 거절한다. */
  fingerprint?: string | null;
  paid?: boolean;
  status?: string | null;
  paid_at?: string | null;
  /** 마감할 때 굳힌 명세의 번호. */
  statement_id?: number | null;
  /** 지난달 조정. */
  adjustments?: unknown[];
}

/** 한 달 화면의 답. */
export interface Month {
  closed?: boolean;
  /** 0 이면 단가와 기사님을 아직 한 번도 저장하지 않았다. */
  settings_version?: number;
  people?: Person[];
  summary?: MonthSummary;
  closing?: Closing;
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
  months?: { month: string; closed?: boolean; total?: Amount }[];
  summary?: YearSummary;
}

/** 서버의 숫자 칸. 소수는 글로 오기도 하고, 모르는 값은 비어 온다. */
type Amount = number | string | null | undefined;

/** 하루에 한 일 한 줄. */
export interface DayLine {
  customer_name?: string | null;
}

export interface ManualLine extends DayLine {
  units?: Amount;
  work?: Amount;
  freight?: Amount;
}

export interface Tax {
  tax_income?: Amount;
  tax_local?: Amount;
  vat?: Amount;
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
}
