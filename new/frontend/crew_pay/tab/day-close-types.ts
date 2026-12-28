/** 일 마감에 쓰는 자료의 모양. */

/** 일 마감한 때와 마감한 사람. */
export interface DayClosed {
  at?: string;
  by?: string;
}

/** 고른 날의 체크와 일 마감. */
export interface DayCloseStatus {
  lines?: number;
  ticked?: number;
  can_close?: boolean;
  /** 마감을 막는 까닭. */
  blocked?: string[];
  /** 마감한 뒤 내용이 바뀐 기사님. */
  changed?: string[];
}
