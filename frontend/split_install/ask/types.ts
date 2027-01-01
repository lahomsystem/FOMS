/** 서버가 주문 화면에 주는 분할시공 값. foms/areas/split_install/service/screen.py 와 같은 모양이다. */

export interface Row {
  title: string;
  names: string;
  word: string;
  tone: string;
}

export interface Product {
  ref: string;
  name: string;
  /** 시공일 아래에 적는 글. 예: `2차 · 도면 1번` */
  note: string;
}

export interface Round {
  no: number;
  day: string;
  label: string;
  products: Product[];
}

export interface Drawing {
  key: string;
  no: number;
  picture: string;
  /** 이미 제품을 아는 도면의 시공일. 모르면 비었다. */
  label: string;
}

/** 도면을 물을 차수. `rest` 는 고르지 않은 도면이 남을 날이고, 그런 날이 없으면 비었다. */
export interface Question {
  day: string;
  label: string;
  names: string;
  rest: string;
}

export interface OrderSplit {
  order_id: number;
  mutation_version: number;
  base_mutation_version?: number;
  can_pick: boolean;
  rows: Row[];
  rounds: Round[];
  files: Drawing[];
  /** 어느 제품 도면인지 모르는 도면의 key. */
  unknown: string[];
  ask: Question | null;
}
