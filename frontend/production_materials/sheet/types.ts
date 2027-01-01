/** 자재 입력 창이 주고받는 자료와 창의 상태. */

export interface Material {
  id: number;
  name: string;
  category: string;
  unit: string;
  models: string[] | null;
  pinned: boolean;
  active: boolean;
}

/** 서버에 저장된 줄. 본사 목록에 없는 자재는 `material_id` 가 비어 있다. */
interface SavedLine {
  material_id: number | null;
  name: string;
  category: string;
  unit: string;
  model_no: string | null;
  qty: number;
}

export interface Sheet {
  no: number | string;
  ident: string;
  key: string;
  state: string;
  factory: number | null;
  label: string | null;
  filename: string | null;
  changed: boolean;
  lines: SavedLine[] | null;
  thumb: string;
}

/** 자재 칸에 적는 셈. 날짜 줄에서는 그 날 몫만 센 것을 따로 받는다. */
interface Tally {
  done: number;
  total: number;
  summary: string | null;
}

export interface OrderSheets extends Tally {
  sheets: Sheet[];
  days?: Record<string, Tally & { keys: string[] }>;
}

/** 모델 번호 하나와 수량. */
export interface Amount {
  model: string | null;
  n: number;
}

/** 같은 자재를 다른 모델 번호로 더 쓴 줄. */
interface AnotherModel extends Amount {
  pid: number;
}

/** 목록에 없어 직접 적은 줄. */
export interface FreeLine extends Amount {
  name: string;
  unit: string;
}

/** 도면 한 장에 넣은 자재. */
export interface SheetState {
  /** 자재 번호마다 넣은 양. */
  v: Record<number, Amount>;
  added: number[];
  free: FreeLine[];
  dup: AnotherModel[];
  none: boolean;
  /** 고치던 것을 버리고 저장된 내용으로 되돌린 도면. */
  back?: boolean;
}

/** 열려 있는 입력 창. */
export interface OpenSheet {
  readonly root: HTMLElement;
  readonly oid: string;
  /** 거짓이면 보기만 한다. */
  readonly write: boolean;
  mats: Material[];
  sheets: Sheet[];
  st: SheetState[];
  /** 불러왔을 때의 내용. 저장하지 않은 것이 있는지 견준다. */
  base: string[];
  cur: number;
  /** 마지막으로 보인 도면. */
  seen?: number;
  toast(text: string): void;
  /** 상태가 바뀐 뒤 창을 다시 그린다. */
  redraw(): void;
}
