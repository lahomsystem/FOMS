/** 뇌 보기가 서버에서 받는 것과 파일끼리 주고받는 것의 모양. */

import type { Around, Neighbour } from '../item/types';

/** 이웃 답의 지식에는 그림이 쓰는 층과 쓰인 횟수도 온다. */
interface BrainExtra {
  layer?: string;
  usage_count?: number;
}

export type BrainAround = Around & { start: Around['start'] & BrainExtra; items: Array<Neighbour & BrainExtra> };

/** 바탕 점 답. 줄 하나는 [키, 유형 번호, 상태 비트, 쓰인 횟수] 다. */
export interface PointsAnswer {
  types?: string[];
  rows?: Array<Array<string | number>>;
}

export interface PointRow {
  key: string;
  type: string;
  flags: number;
  usage: number;
}

/** 이웃 답에 나오는 지식 하나. */
export interface AroundItem {
  status?: string;
  stale?: boolean;
}

/** 자리를 정할 때 보는 것. */
export interface Placed {
  key: string;
  type: string;
  layer?: string;
  region?: string;
}

export interface ScreenEnv {
  width?: number;
  coarse?: boolean;
  hover?: boolean;
  webgl?: boolean;
  renderer?: string;
}

export interface CanShow {
  show: boolean;
  reason: 'phone' | 'no_webgl' | 'software' | null;
}

/** 고른 항목(from)에서 이웃(to)으로 가는 줄. 수는 점 번호다. */
export interface Link {
  from: number;
  to: number;
  kind: string;
}

/** 이름표 하나. idx 는 점 번호다. */
export interface Named {
  idx: number;
  name: string;
  type: string;
}

/** 칸 기준 화면 자리(px)와 깊이. */
export interface Projected {
  x: number;
  y: number;
  depth: number;
}
