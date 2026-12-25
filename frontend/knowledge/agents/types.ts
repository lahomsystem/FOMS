/** AI 직원 화면이 주고받는 것의 꼴. */

export interface Badge {
  text: string;
  tone: string;
}

/** 왼쪽 목록의 직원 하나. `icon` 은 'i-chat' 처럼 'i-' 가 붙은 class. */
export interface AgentItem {
  key: string;
  label: string;
  icon: string;
  tag: Badge;
  sub: string;
}

export interface Choice {
  value: number;
  label: string;
}

export interface Rate {
  pct: number | null;
  approved: number;
  decided: number;
}

/** 할 일 한 줄. */
export interface Duty {
  key: string;
  label: string;
  level: number | null;
  level_label: string;
  tone: string;
  new: boolean;
  editable: boolean;
  choices: Choice[];
  rate: Rate | null;
  count: number | null;
  note: string | null;
}

export interface Failure {
  label: string;
  code: string | null;
  at: string | null;
  href: string | null;
}

export interface Usage {
  days?: number;
  avg_ms?: number | null;
  count?: number | null;
  unit?: string;
  cost?: string | null;
  cost_days?: number;
}

export interface RunStep {
  what: string;
  tool: string | null;
  detail: string | null;
  ms: number | null;
  state: string | null;
}

export interface Run {
  at: string | null;
  total_ms: number | null;
  per_step: boolean;
  steps: RunStep[];
  outcome: string;
  proposals: number;
  who: string | null;
}

/** 직원 하나 자세히(부품이 그리는 몫). */
export interface AgentDetail {
  key: string;
  label: string;
  model: string | null;
  status: Badge;
  about: string;
  reads: { icon: string; label: string; help: string }[];
  tools: { name: string; what: string; new: boolean }[];
}

export interface HeadRefs {
  name: Element;
  tags: Element;
  about: Element;
}

export interface TraceRefs {
  list: Element;
  foot: Element;
  title: Element;
  who: HTMLElement | null;
  sum: HTMLElement;
  text: Element;
}

/** 'AI 시험' 결과 한 줄 가운데 글 칸이 쓰는 값. */
export interface ShortLine {
  text?: string | null;
  meaning?: string | null;
  short?: { id: string; question: string; lack: string }[];
}

/** 채점할 상담 하나. */
export interface MarkItem {
  id: number;
  kind: 'draft' | 'handoff';
  question: string;
  staff_reply: string;
  draft?: string | null;
  handoff?: string | null;
}

export interface MarksView {
  items?: MarkItem[];
  graded_today?: number;
  left?: number;
  fail_kinds?: { code: string; label: string }[];
}

export interface MarkSaved {
  graded_today: number;
  left: number;
}

/** 직원이 고친 답 하나(시험에 넣을지 · 넣은 문제). */
export interface GrowItem {
  id: number;
  question: string;
  draft: string;
  staff: string;
  code: string;
}

export interface GrowView {
  pending?: GrowItem[];
  added?: GrowItem[];
  added_cap?: number;
}

export interface ActionButton {
  label: string;
  cls: string;
  action: 'approve' | 'reject' | 'remove';
}

/** 직원 하나 자세히(화면 전체). `evals` 는 상담 AI 와 지식 물어보기만 있다. */
export interface AgentPage extends AgentDetail {
  reads_note: string | null;
  duties: Duty[];
  failures: Failure[];
  usage: Usage;
  run: Run | null;
  foot: string | null;
  evals?: EvalsData | null;
}

/** 지시문 보기 창. */
export interface Instructions {
  label: string;
  note: string | null;
  sections: { title: string; text: string }[];
}

/** 'AI 시험' 결과 줄 하나. */
export interface EvalRow extends ShortLine {
  key: string;
  label: string;
  pct: number | null;
  verdict: Badge;
}

export interface LastRun {
  at: string | null;
  progress: string;
  status_label: string;
  reason: string | null;
  model: string | null;
  cost?: string | null;
}

/** 시험 설정(ADMIN 에게만 온다). */
export interface EvalSettings {
  cap_usd: number | string;
  past_size: number;
  risk_size: number;
  past_target_pct: number;
  repeats: number;
  fixed?: { count: number; day: string | null } | null;
}

export interface EvalFailure {
  code: string;
  label: string;
  reason: string;
}

export interface EvalsData {
  rows?: EvalRow[];
  failures?: EvalFailure[];
  last: LastRun | null;
  running: boolean;
  note?: string;
  can_run?: boolean;
  blocked?: { code: string; message: string } | null;
  settings?: EvalSettings | null;
}
