/** 찾기 · 지식 목록 화면이 서버에서 받는 자료의 모양. */

import type { Display, Item, Names } from '../lib/types';

/** 표 · 찾기 결과의 한 줄. */
export interface Row extends Item {
  layer?: string;
  brand?: string;
  grade?: string | null;
  risk_grade?: string | null;
  usage_count?: number;
  open_changes?: number;
  conflicts?: number;
  checked_at?: string | null;
  checked_by?: string | null;
  stale_after?: string | null;
  text?: string;
}

export interface KeyField {
  path: string;
  label: string;
  shown?: string | null;
}

export interface LinkGroup {
  kind: string;
  label?: string | null;
  direction?: string;
  count?: number | string;
}

/** 지식 하나의 상세 답(미리 보기가 쓰는 칸). */
export interface Detail {
  item: Row;
  labels?: { pref?: string };
  key_fields?: KeyField[];
  links?: LinkGroup[];
}

export interface ErpLink {
  rel?: string;
  type_label?: string;
  label?: string;
  note?: string;
}

/** '쓰인 곳' 답. */
export interface Usage {
  days: number;
  by_reader?: Record<string, number>;
  erp_links?: ErpLink[];
}

export interface Group {
  type: string;
  count: number;
  items?: Row[];
}

export interface SearchAnswer {
  total: number;
  groups?: Group[];
}

export interface TableAnswer {
  rows: Row[];
  page: number;
  pages: number;
  total: number;
  per_page: number;
  type_counts?: Record<string, number>;
}

/** 화면의 data-* 에서 읽은 것. */
export interface Context {
  display: Display;
  icons: Names;
  counts: Record<string, number>;
  itemBase: string;
  itemApi: string;
  pageUrl: string;
  searchUrl: string | null;
  tableUrl: string | null;
  exportUrl: string | null;
  usage: boolean;
}
