/** 승인 대기 'AI 업무 제안' 보기 — 서버 답의 꼴과 바탕(승인 대기 화면)에 바라는 것. */

export interface ErpEvidence {
  kind: string;
  label?: string;
  href?: string | null;
}

export interface ErpCard {
  id: number | string;
  agent: string;
  agent_label?: string;
  action_label?: string;
  title: string;
  created_at?: string | null;
  field?: string;
  before?: string;
  after?: string;
  evidence?: ErpEvidence[];
  mode: string;
  phone_ok?: boolean;
  base_changed?: boolean;
  status?: string;
  snoozed?: boolean;
  order_href?: string | null;
}

export type ErpValue = string | number | boolean | number[] | null | undefined;

export interface ErpChoice {
  value: string | number;
  label: string;
}

export interface ErpParam {
  name: string;
  label: string;
  kind: string;
  value?: ErpValue;
  choices?: ErpChoice[];
  required?: boolean;
}

export interface ErpDetail extends ErpCard {
  reason?: string | null;
  changes?: { field: string; before: string; after: string }[];
  steps?: string[];
  rate?: { days?: number; pct?: number | null };
  params?: ErpParam[];
  base_version?: number | null;
  source_label?: string;
  change_reason?: { required?: boolean; codes?: ErpChoice[] };
  done?: { status: string; label: string; by?: string; at?: string };
}

export interface ErpCounts {
  total?: number;
  snoozed?: number;
  by_agent?: Record<string, number>;
}

/** GET /api/erp-actions/inbox 의 data. */
export interface ErpList {
  cards?: ErpCard[];
  counts?: ErpCounts;
  reject_codes?: ErpChoice[];
}

/** 결정 요청의 data — 거절당해도 코드 · 새 카드 · 까닭이 올 수 있다. */
export interface ErpOutcome {
  message?: string;
  code?: string;
  card?: ErpDetail;
  reason?: string;
}

/** 카드 · 옆 창을 그릴 때 함께 넘기는 것. */
export interface ErpCtx {
  rejectCodes: ErpChoice[];
  today: string;
  phone: boolean;
  selected: number | string | null;
}

/** 승인 대기 바탕이 내주는 것 — 수 · 옆 창 · 폰 여부. */
export interface ErpHost {
  isPhone(): boolean;
  setCount(kind: 'actions' | 'snoozed', n: number): void;
  openAside(node: HTMLElement): void;
  closeAside(): void;
}
