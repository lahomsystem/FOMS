/** 완료 화면이 서버(/api/orders/completion)에서 받는 자료의 모양. */

/** 사진 묶음: 시공 사진인가 AS 사진인가. */
export type PhotoKind = 'as' | 'construction';

/** 화면 갈래: 시공 기사 · 영업 · 관리자. */
export type ScreenView = 'field' | 'sales' | 'boss';

export interface Photo {
  view_url?: string;
  small_url?: string;
  download_url?: string;
  file_type?: string;
  category?: string;
  filename?: string;
  storage_key?: string;
  uploader_side?: string;
  /** 고객 사인에만 실려 온다. */
  signed_by_name?: string;
}

/** 재시공이 열린 집에만 실려 온다. */
export interface Remake {
  label: string;
  items_text?: string;
  visit_date?: string;
  visit_label?: string;
}

/** 크게 보기 창이 쓰는 칸들. 주문도, 방문 기록을 주문처럼 바꾼 것도 이 모양이다. */
export interface ViewerOrder {
  id: number;
  customer_name?: string | null;
  workers?: string[];
  /** 제품마다 시공자를 나눈 집에만 있다. 시공자를 안 적은 제품은 이름이 빈 글이다. */
  worker_items?: { name: string; items: string[] }[];
  /** 둘 이상이 시공한 집에만 있다. 시공 사진을 사람마다 나눈 묶음이고, `construction_photos` 도 이 차례다. */
  photo_groups?: { kind: 'office' | 'other' | 'shared' | 'worker'; name: string; people?: string[]; note: string; photo_ids: number[] }[];
  as_workers?: string[];
  manager_name?: string | null;
  items_label?: string | null;
  product_summary?: string | null;
  as_visit_date?: string | null;
  construction_iso?: string | null;
  as_content_text?: string | null;
  completion_note?: string | null;
  remaining_summary?: string | null;
  construction_photos?: Photo[];
  signature?: Photo | null;
  /** 방문 기록을 볼 때만 있다: 그날 한 일, 사진을 더 올릴 수 없다는 표시. */
  visit_word?: string;
  no_upload?: boolean;
}

export interface Order extends ViewerOrder {
  status: string;
  address?: string | null;
  phone?: string | null;
  this_week?: boolean;
  main_done?: boolean;
  completed_at?: string | null;
  construction_label?: string | null;
  as_completed_date?: string | null;
  as_received_date?: string | null;
  as_visit_label?: string | null;
  worker_count?: number;
  photo_count?: number;
  as_photo_count?: number;
  remake?: Remake | null;
  /** 본 시공일 줄로 그리는 사본에만 단다. */
  onConstructionDay?: true;
  isVisit?: undefined;
}

/** 그날 한 일: 일부 시공 · 시공 불가 · 재시공 완료. AS 방문에는 없다. */
export type WorkDayKind = 'partial' | 'fail' | 'redone';

/** AS 방문 한 번, 또는 미완료로 다녀온 하루. */
export interface Visit {
  id: string;
  order_id: number;
  order_no: string;
  customer_name?: string | null;
  installer: string;
  manager_name?: string | null;
  visit_date?: string | null;
  visit_time: string;
  verdict?: string;
  round?: number;
  next_round?: number | null;
  photo_count: number;
  photos?: Photo[];
  as_content?: string | null;
  installer_note?: string | null;
  note?: string | null;
  /** 일부만 끝낸 날에 남아 있던 제품. */
  remaining?: string | null;
  kind?: WorkDayKind;
  /** 불러올 때 단다. 주문 줄과 갈라 보는 표시다. */
  isVisit: true;
}

/** 날짜 묶음에 놓이는 줄 하나. */
export type Row = Order | Visit;

export interface Week {
  total: number;
  done: number;
  as: number;
  left: number;
  label: string;
}
