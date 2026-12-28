/** 태블릿 실측 양식이 다루는 자료의 모양. 서버의 주문 문서는 칸이 많아 양식이 쓰는 것만 적는다. */

/** 숫자 칸은 글자로도 숫자로도 온다. */
export type Loose = string | number | null;

/** 규격 한 줄이나 제품 한 줄처럼 칸 이름으로 값을 꺼내는 묶음. */
export type Fields = Record<string, unknown>;

export interface Party extends Fields {
  name?: string;
  phone?: string;
}

export interface DaySchedule extends Fields {
  date?: string | null;
  time?: string | null;
  raw?: string | null;
}

export interface Item extends Fields {
  product_name?: string;
}

/** 서버가 준 주문 문서(structured_data). */
export interface OrderDoc extends Fields {
  parties?: Record<string, Party | undefined>;
  site?: Fields & { address_full?: string; address_main?: string; address_detail?: string };
  flags?: Fields;
  workflow?: Fields & { stage?: string };
  notes?: Fields;
  shipment?: Fields;
  schedule?: { measurement?: DaySchedule; construction?: DaySchedule } & Fields;
  items?: Item[];
  payment?: Fields;
  totals?: Fields;
}

/** 문서 밖의 주문 칸. 바뀐 것만 보내려고 처음 값을 따로 둔다. */
export interface TopFields {
  received_date: string;
  received_time: string;
  is_self_measurement: boolean;
  is_regional: boolean;
  construction_type: string;
}

export interface Amounts {
  deposit: Loose;
  discount: Loose;
  freeText: string;
  freeAmount: Loose;
  /** 둘째 줄부터의 추가 항목. 저장된 글 그대로다. */
  freeRest?: string;
  cashReceipt: string;
  balanceNote: string;
}

export interface Photo extends Fields {
  id?: number;
}

/** 목록에서 고른 손님 카드가 넘긴 값. */
export type CardContext = Fields;

export interface OpenOrder {
  orderId: string;
  ctx: CardContext;
  structured: OrderDoc;
  notes: string;
  schemaVersion: number;
  confidence: unknown;
  /** 다른 사람이 먼저 고쳤는지 가리는 번호. 저장할 때마다 함께 보낸다. */
  mutationVersion: number | null;
  conflict: boolean;
  canToggleFlags: boolean;
  canToggleFactory2: boolean;
  topBaseline: TopFields;
  top: TopFields;
  amounts: Amounts;
  paymentBase: Fields;
  ordererDirect: boolean;
  activeItem: number;
  activeTab: string;
  convText: string;
  photos: Photo[];
  saving: boolean;
  pendingSave: boolean;
  dirty: boolean;
  saveTimer: number | null;
}
