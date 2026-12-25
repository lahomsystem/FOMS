/** 서버가 물어보기 화면에 내려 주는 자료의 모양. */

import type { Display } from '../lib/types';

/** 답의 근거가 된 회사 지식 하나. `followed` 는 연결을 따라가다 찾은 것이다. */
export interface Evidence {
  key: string;
  name: string;
  type: string;
  confidence?: string | null;
  checked_at?: string | null;
  followed?: boolean;
}

export interface Check {
  key: string;
  name: string;
  why?: string | null;
}

export interface MaskedKind {
  label: string;
  n: number;
}

export interface Visit {
  kind: string;
  label: string;
  day: string;
  time_label?: string | null;
  state: string;
  state_label?: string | null;
}

export interface Tool {
  name: string;
  label: string;
  what: string;
  ms: number;
}

export interface ErpOrder {
  id: number;
  stage: string;
  stage_label?: string | null;
  stage_tone?: string;
  products?: string[];
  manager_label?: string | null;
  masked?: string[];
}

/** 답이 읽은 주문과 방문 일정. */
export interface ErpRead {
  order?: ErpOrder | null;
  visits?: Visit[];
  tools?: Tool[];
  change_asked?: boolean;
}

/** 답 하나. 새로 물었을 때와 지난 질문을 다시 볼 때 모양이 같고, 때에 따라 빠지는 칸이 있다. */
export interface Answer {
  id: number;
  answer?: string;
  unknown?: boolean;
  question?: string;
  masked?: MaskedKind[];
  masked_count?: number;
  found?: number;
  team?: string | null;
  team_label?: string;
  team_sent?: boolean;
  gap?: boolean;
  evidence?: Evidence[];
  checks?: Check[];
  confidence?: string | null;
  certainty?: string | null;
  left_today?: number;
  card_links?: boolean;
  kind?: string | null;
  erp?: ErpRead | null;
  feedback?: string | null;
  asked_at?: string | null;
  mine?: boolean;
}

export interface AskState {
  enabled?: boolean;
  is_admin?: boolean;
  cap_ready?: boolean;
  can_ask?: boolean;
  left_today?: number;
}

export interface HistoryRow {
  id: number;
  text?: string;
  unknown?: boolean;
  erp?: boolean;
  certainty_label?: string;
  ask_label?: string;
  asked_at?: string | null;
}

export interface History {
  today?: HistoryRow[];
  week?: HistoryRow[];
}

export interface FeedbackResult {
  raised?: unknown[];
}

export interface TeamSent {
  already?: boolean;
  team_label: string;
  sent: number;
}

/** 답 카드를 그릴 때 함께 주는 값. */
export interface CardOptions {
  display: Display;
  items: string | null;
  elapsed?: number;
  clock?: string;
  mine?: boolean;
}

export interface SettingField {
  name: string;
  kind: string;
  value?: unknown;
  choices?: { value: unknown; label?: string }[];
}

export interface Gap {
  label: string;
  count: number;
  wrong?: number;
  last: string;
}

export interface Gaps {
  layers?: Record<string, Gap[]>;
}

/** 화면 뿌리의 data- 칸에서 읽은 주소. */
export interface Urls {
  state: string;
  ask: string;
  history: string | null;
  feedback: string | null;
  question: string | null;
  team: string | null;
  items: string | null;
}
