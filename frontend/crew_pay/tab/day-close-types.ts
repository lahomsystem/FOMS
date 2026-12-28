/** 일 마감에 쓰는 자료의 모양. */

/** 일 마감한 때와 마감한 사람. */
export interface DayClosed {
  at?: string;
  by?: string;
  /** 확인할 것이 남은 채 마감했다. */
  forced?: boolean;
}

/** 고른 날의 체크와 일 마감. */
export interface DayCloseStatus {
  lines?: number;
  ticked?: number;
  can_close?: boolean;
  /** 남은 것을 그대로 두고 마감할 수 있다. */
  can_force?: boolean;
  /** 마감을 막는 까닭. 강제로 마감할 수 있으면 남은 확인이다. */
  blocked?: string[];
  /** 마감한 뒤 내용이 바뀐 기사님. */
  changed?: string[];
}
