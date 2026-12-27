/** 자재 목록 관리 화면이 주고받는 자료의 꼴. */

export interface Material {
  id: number;
  name: string;
  category: string;
  unit: string;
  models: string[];
  pinned: boolean;
  active: boolean;
  sort_order: number;
  updated_at: string | null;
  updated_by_name: string | null;
}

/** 목록에 없어 공장이 손으로 적은 자재. */
export interface FreeName {
  name: string;
  unit: string;
  count: number;
  last_at: string | null;
  last_by_name: string | null;
}

export type Changes = Partial<Pick<Material, 'name' | 'category' | 'unit' | 'models' | 'pinned' | 'active'>>;

/** 표에서 누른 것을 저장하는 쪽. */
export interface Actions {
  patch(item: Material, fields: Changes): void;
  move(index: number, direction: number): void;
  pick(category: string): void;
  promote(entry: FreeName): void;
}

export interface AdminState {
  items: Material[];
  free: FreeName[];
  /** 보고 있는 종류. 'ALL' 이면 모두 보인다. */
  cat: string;
  readonly canEdit: boolean;
  readonly cats: string[];
  readonly units: string[];
  readonly on: Actions;
}
