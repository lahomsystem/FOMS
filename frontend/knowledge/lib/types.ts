/** 서버가 회사 지식 화면에 내려 주는 자료의 모양. */

/** 코드 → 화면에 보일 이름. */
export type Names = Record<string, string>;

export interface TypeInfo {
  label: string;
  color: string;
  icon: string;
}

/** `out` 은 시작 쪽에서, `in` 은 끝 쪽에서 부르는 이름. */
export interface LinkInfo {
  label: string;
  color: string;
  out: string;
  in: string;
}

/** 화면마다 똑같이 쓰는 이름표. 서버가 `data-display` 에 싣는다. */
export interface Display {
  types?: Record<string, TypeInfo>;
  type_order?: string[];
  groups?: TypeGroup[];
  links?: Record<string, LinkInfo>;
  link_order?: string[];
  layers?: Names;
  brands?: Names;
  statuses?: Names;
  confidences?: Names;
  grades?: Names;
  ops?: Names;
  sorts?: Names;
  checks?: Names;
  fields?: Names;
  gates?: Names;
  gate_values?: Names;
  rejects?: Names;
  visibilities?: Names;
  choices?: Record<string, Names>;
}

export interface TypeGroup {
  key: string;
  label: string;
  types?: string[];
}

/** 목록 · 찾기 결과에 나오는 지식 하나. */
export interface Item {
  key: string;
  name: string;
  type: string;
  status?: string;
  confidence?: string;
  stale?: boolean;
  needs_check?: boolean;
  snippet?: string;
}

/** 지식의 칸에 들어가는 값. */
export type FieldValue = string | number | boolean | null | undefined | string[] | Record<string, unknown>;

/** 제안이 바꾸는 칸 한 줄. */
export interface FieldChange {
  field: string;
  label?: string;
  unit?: string | null;
  before?: FieldValue;
  after?: FieldValue;
  /** 고쳐서 승인하기 전에 처음 제안한 값. 고치지 않았으면 이 칸이 없다. */
  proposed?: FieldValue;
  editable?: boolean;
  datatype?: string;
  choices?: string[];
  unchanged?: boolean;
}

export interface Gate {
  name: string;
  value: string;
}

export interface LinkView {
  kind: string;
  from: string;
  to: string;
  from_label?: string;
  to_label?: string;
  sentence?: string;
  question?: string;
}

/** 제안 하나. */
export interface Change {
  id: number;
  op: string;
  grade?: string;
  ai?: boolean;
  action?: string;
  proposer?: string;
  reason?: string;
  photos?: string[];
  evidence?: string[];
  fields?: FieldChange[];
  edit_extra?: FieldChange[];
  base_version?: number | null;
  base?: { changed?: boolean; current?: number | null; flagged_at?: string | null };
  gates?: Gate[];
  meaning?: string;
  confirm?: { field: string; value: string } | null;
  phone_ok?: boolean;
  bulk_ok?: boolean;
  link?: LinkView | null;
  created_at?: string | null;
  sentence?: string;
  visible_to?: string;
}

export interface Similar {
  count: number;
  first: string | null;
  last: string | null;
}

export interface Backing extends Similar {
  deleted?: number;
}

export interface Touches {
  total: number;
  items: { name: string }[];
}

/** 승인 대기 카드. 같은 지식을 고치는 제안은 `attached` 에 붙는다. */
export interface Card {
  id: number;
  key: string;
  name: string;
  title?: string;
  bin?: string;
  type: string;
  layer?: string;
  brand?: string;
  usage_count?: number;
  version?: number | null;
  exists?: boolean;
  copies?: number;
  main: Change;
  attached?: Change[];
  similar?: Similar;
  touches?: Touches;
  backing?: Backing;
  waiting?: number;
  unsure?: boolean;
  lane?: string;
}

export interface Choice {
  value: string;
  label: string;
}

/** 이름 있는 동작. 서버가 `data-actions` 에 싣는다. */
export interface ActionSpec {
  name: string;
  label: string;
  params: { name: string; choices?: Choice[] }[];
}
