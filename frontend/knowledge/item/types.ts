/** 지식 상세 화면이 서버에서 받는 자료의 모양. */

import type { ErpLink } from '../search/types';

/** 이웃 그림 · 목록의 점 하나. */
export interface Point {
  key: string;
  name: string;
  type: string;
  status?: string;
  stale?: boolean;
}

/** 시작 지식에서 몇 걸음 떨어졌고 어떤 연결로 닿았는지 함께 온다. */
export interface Neighbour extends Point {
  depth: number;
  via: string[];
}

export interface Edge {
  kind: string;
  from: string;
  to: string;
}

/** `GET /api/brain/around` 답. */
export interface Around {
  start: Point;
  items: Neighbour[];
  edges: Edge[];
  counts: Record<string, number>;
  total: number;
  truncated: boolean;
}

/** 쓰인 곳의 최근 줄 하나. */
export interface Recent {
  day: string;
  agent_label: string;
  text?: string;
  state: string;
  tone: string;
}

/** 연결된 ERP 항목 하나. */
export interface ItemErpLink extends ErpLink {
  type?: string;
}

/** 쓰인 곳 답. */
export interface ItemUsage {
  by_reader?: Record<string, number>;
  recent?: Recent[];
  erp_links?: ItemErpLink[];
}

/** 제안 · 되돌리기를 보낸 답. */
export interface Proposed {
  message: string;
  applied?: boolean;
  ask?: boolean;
  warnings?: string[];
}
