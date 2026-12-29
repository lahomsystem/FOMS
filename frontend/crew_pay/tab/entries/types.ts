/** 서버가 주는 기록 가운데 추가 금액과 직접 고친 금액의 꼴. */

/** 단가와 자수로 고쳤는지, 금액을 바로 적었는지. */
export type OverrideMode = 'RATE_UNITS' | 'AMOUNT';

/** 같은 품목을 함께 시공한 다른 기사님. */
export interface CoWorker {
  worker: string;
  override_entry_id?: number | null;
  /** 두 사람이 확인해 잠긴 줄이라 확인을 풀기 전에는 고칠 수 없다. */
  locked?: boolean;
}

/** 이미 넣은 추가 금액 한 줄. */
export interface ExtraLine {
  order_id?: number | null;
  item_ref?: string | null;
  label?: string | null;
  qty?: number | string | null;
  amount?: number | string | null;
  created_at?: string | null;
  created_by?: string | null;
  reason?: string | null;
  entry_id?: number | null;
  extra_key?: string | null;
  /** 함께 시공한 분과 나눠 넣었으면 그 근거. `alone` 은 나눈 뒤 이 사람 것만 따로 고친 것이다. */
  split?: { total: number | null; people: number | null; alone: boolean } | null;
}
