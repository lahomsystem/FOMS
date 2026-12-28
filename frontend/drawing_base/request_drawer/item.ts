/** 서랍이 다루는 줄과 묶음의 생김새. */

/** 줄 하나. 서버는 줄마다 쓰는 칸만 채워 보낸다. */
export interface Item {
  id: number;
  src: string;
  status: string;
  title?: string;
  who?: string | null;
  /** 받은 시각. 차례를 세울 때 쓴다. */
  at?: string;
  at_text?: string | null;
  order_id?: number | null;
  customer?: string | null;
  due?: string | null;
  /** 영업일로 센 남은 날. 없으면 달력 날 수로 센다. */
  dday?: number | null;
  late?: boolean;
  urgent?: boolean;
  unseen?: boolean;
  mine?: boolean;
  target?: string | null;
  text?: string | null;
  sub?: readonly [string, string] | null;
  pen?: { url?: string | null; thumb?: string | null; by?: string | null } | null;
  open_url?: string | null;
  /** 한 줄로 합쳐진 알림들의 번호. */
  note_ids?: number[] | null;
  /** 도면을 보낸 AS 줄이 아직 AS 칸에 남아 있는지. */
  as_box?: boolean;
  sent_at?: string | null;
  visit?: string | null;
}

/** 목록 위의 칩과 스위치로 고른 것. */
export interface Filters {
  src: string;
  unseen: boolean;
  open: boolean;
  mine: boolean;
}

export interface Group {
  kind: 'date' | 'urgent' | 'as' | 'as-done' | 'late' | 'due' | 'none';
  due?: string;
  items: Item[];
}

export const WEEK = ['일', '월', '화', '수', '목', '금', '토'];
