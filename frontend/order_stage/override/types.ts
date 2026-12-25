/** 단계 바꾸기 창의 파일들이 주고받는 값의 모양. */

/**
 * 주문 화면의 여러 스크립트가 window 에 바로 고쳐 쓰는 값.
 * 언제든 바뀌므로 `ask` 로 찾지 않고 쓸 때마다 window 에서 읽는다.
 */
export type OrderPage = Window & {
  MY_ROLE?: string | null;
  /** 이 화면이 마지막으로 받은 주문의 판 번호. */
  __erpLastMutationVersion?: number | null;
};

/** 서버가 막은 주문 한 건. */
export interface BlockedOrder {
  order_id: number;
  remaining_summary?: string | null;
}

/** 단계를 바꾼 뒤 서버가 주는 내용. 한 건일 때와 여러 건일 때 오는 칸이 다르다. */
export interface StageData {
  as_overlay_kept?: boolean;
  results?: { as_overlay_kept?: boolean }[] | null;
  blocked?: BlockedOrder[] | null;
  mutation_version?: number;
  skipped_as?: { order_id: number }[] | null;
  warning?: string | null;
}

export interface StageAnswer {
  success?: boolean;
  code?: string | null;
  message?: string | null;
  error?: string | null;
  data?: StageData | null;
}

/** 단계 바꾸기 창을 열 때 넘기는 값. */
export interface OpenOptions {
  orderId?: number | string | null;
  orderIds?: (number | string)[] | null;
  fromStage?: string | null;
  fromStages?: (string | null | undefined)[] | null;
  toStage?: string | null;
  bulk?: boolean;
  /** 넘기지 않으면 화면의 여는 단추에서 읽는다. */
  drawingStatus?: string | null;
  skipReload?: boolean;
  onSuccess?: (answer: StageAnswer) => void;
  onCancel?: () => void;
}

/** 막힌 요청을 까닭과 함께 다시 보낼 때 넘기는 값. */
export interface RetryRequest {
  url: string;
  method?: string;
  headers?: Record<string, string> | null;
  body?: object | null;
  code?: string | null;
  message?: string | null;
  title?: string;
}

/** 다시 보내지 않았으면 `reason` 은 보내지 않은 까닭이고, 보냈으면 관리자가 적은 글이다. */
export type RetryResult<Answer> =
  | { retried: false; reason: 'not-admin' | 'not-retryable' | 'no-sheet' | 'cancelled' }
  | { retried: true; ok: boolean; status: number; data: Answer | null; reason: string; error?: string };
