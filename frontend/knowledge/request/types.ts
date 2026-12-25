/** 문장으로 고치기 화면이 서버에서 받는 값. */

export interface RequestRow {
  id: number;
  status: string;
  status_label: string;
  summary?: string;
  text?: string;
  created_at?: string | null;
  lines?: number;
  applied?: number;
  pending?: number;
}

export interface RequestList {
  items: RequestRow[];
  page: number;
  pages: number;
  total: number;
}

export interface Started {
  id?: number;
}

/** 상태 → [색 이름, 옅은 바탕인지]. */
export type Tones = Record<string, [string, boolean]>;
