/** 단가표 자료의 모양. 서버가 주는 판 하나 안에 카테고리, 줄, 계산 정보가 차례로 들어 있다. */

export type Cell = string | number | null;

/** 계산 방법마다 더 적는 값. 치수 단위는 mm 다. */
export interface Condition {
  dim?: string;
  min?: number;
  max?: number;
  group?: string;
  /** 가장 큰 구간을 넘으면 더할 줄의 key. */
  over_key?: string;
  per?: number;
}

/** 줄 하나에 붙은 계산 정보. 이름 칸과 금액 칸을 자리 번호로 가리킨다. */
export interface Item {
  key: string;
  name_col: number;
  price_col: number;
  role: string;
  unit: string;
  kind: string;
  cond?: Condition;
  partner_label?: string;
  pick_names?: string[];
  for_products?: string[];
  pickable?: boolean;
  /** [대분류, 중분류] */
  tree?: string[];
  tree_by_name?: Record<string, string[]>;
}

export interface Row {
  cells: Cell[];
  items: Item[];
}

export interface Category {
  title: string;
  side: string;
  headers: string[];
  types: string[];
  rows: Row[];
}

export interface Sheet {
  brand?: string;
  /** 새 줄에 붙일 key 의 마지막 번호. */
  seq?: number;
  categories: Category[];
  /** 대분류를 보일 차례. */
  tree_order?: string[];
}

export interface Version {
  id: number;
  version: number;
  label: string;
  effective_from: string | null;
  status: string;
  created_by?: string;
}

export interface VersionDetail extends Version {
  sheet: Sheet;
}

export interface Imported {
  brands?: string[];
  sheets: Record<string, Sheet>;
}

/** 표와 오른쪽 칸, 제품 분류가 함께 쓰는 것. 고친 뒤에는 changed 를 불러 표를 다시 그린다. */
export interface SheetContext {
  editable(): boolean;
  changed(): void;
  describe(item: Item): { name: string; included: boolean; priceText: string };
  /** '넘친 만큼'으로 계산하는 줄. */
  overItems(): { key: string; name: string }[];
}
