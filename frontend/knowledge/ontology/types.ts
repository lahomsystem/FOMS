/** 온톨로지 화면이 서버에서 받는 값의 꼴. 답을 만드는 곳은 `service/plan/ontology_view.py` 다. */

import type { Names } from '../lib/types';

/** 화면에서 고른 것. `kind` 는 주소의 갈래, `id` 는 유형 이름이고 유형이 없는 갈래는 'all' 이다. */
export interface Pick {
  kind: string;
  id: string;
}

export interface TypeRow {
  type: string;
  label: string;
  count: number;
  icon?: string;
  standard?: string;
  layers?: string[];
}

export interface LinkKindRow {
  kind: string;
  label: string;
  standard: string;
  from: LinkEnd[];
  to: LinkEnd[];
  count: number;
  open: boolean;
}

/** 연결 끝. 묶음 전체면 `group`, 유형 하나면 `type` 이 온다. */
export interface LinkEnd {
  type?: string;
  group?: string;
}

export interface ActionRow {
  name: string;
  label: string;
  summary: string;
  stage: string;
  agent: boolean;
}

export interface Need {
  type: string;
  label: string;
  erp: boolean;
  count: number;
  have: boolean;
}

export interface LinkNeed {
  kind: string;
  label: string;
  count: number;
  have: boolean;
}

export interface ExamMark {
  right: number;
  judged: number;
}

export interface CqRow {
  id: string;
  domain?: string;
  question: string;
  basis?: string;
  needs?: Need[];
  links?: LinkNeed[];
  human?: boolean;
  covered?: boolean;
  exam?: ExamMark | null;
  state?: string;
}

export interface Cq {
  rows?: CqRow[];
  covered: number;
  total: number;
  /** ERP 재료를 세기 전 수. ERP 칸이 있을 때만 온다. */
  covered_before?: number | null;
  linked_pct?: number | null;
  answered?: number;
  untested?: number;
  short?: number;
  human?: number;
  exam_info?: { run_at?: string | null; tagged: number; untagged: number } | null;
}

export interface Health {
  unlinked: number;
  violations?: Record<string, number>;
  violations_total: number;
}

export interface ErpTypeRow {
  type: string;
  label: string;
  sub: string;
  icon: string;
  readable?: boolean;
  masked?: number;
}

export interface ErpActionRow {
  name: string;
  label: string;
  wraps: string;
  wraps_label: string;
  wraps_code: string;
  target: string;
  target_label: string;
  level_label: string;
  mode: string;
  where: string;
}

export interface Erp {
  types: ErpTypeRow[];
  actions: ErpActionRow[];
  cq_erp: number;
}

/** 왼쪽 목록과 오른쪽 점검 칸의 자료. */
export interface Summary {
  groups?: { key: string; label: string; types?: TypeRow[] }[];
  links?: LinkKindRow[];
  actions?: ActionRow[];
  cq?: Cq;
  health?: Health;
  total?: number;
  group_labels?: Names;
  erp?: Erp;
}

export interface PropRow {
  path: string;
  label: string;
  datatype: string;
  required: string;
  unit: string | null;
  low: number | null;
  high: number | null;
  choices: { value: string; label: string }[];
  standard: string;
  filled: number;
  total: number;
}

export interface TypeLinkRow {
  kind: string;
  label: string;
  direction: 'out' | 'in';
  phrase: string;
  ends: LinkEnd[];
  min: number;
  max: number | null;
  count: number;
  standard: string;
  external: string[];
}

/** 지식 유형 하나의 상세. */
export interface TypeDetail extends TypeRow {
  props: PropRow[];
  schema: boolean;
  links: TypeLinkRow[];
  examples: { key: string; name: string; brand: string | null; status: string }[];
  cq: string[];
}

export interface ErpProp {
  key: string;
  name: string;
  column: string;
  shape: string;
  access: string;
  access_label: string;
  via: string;
  note: string;
}

export interface ErpSource {
  table?: string;
  json?: string | null;
  text?: string;
  read_path?: string;
  history?: string;
}

/** ERP 물건 종류 하나의 상세. */
export interface ErpDetail extends ErpTypeRow {
  read_note?: string;
  hidden?: number;
  source?: ErpSource;
  knowledge: { type: string; label: string }[];
  props: ErpProp[];
  links: { rel: string; direction: 'out' | 'in'; type: string; label: string }[];
  actions: ErpActionRow[];
  cq: string[];
}
