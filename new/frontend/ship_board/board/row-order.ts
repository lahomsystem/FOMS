/** 일정판 줄을 세우는 차례. AS 는 뒤로, 그다음 시공자 · 담당자 · 주문 번호 차례다. */

export interface RowKeys {
  /** 보통 주문은 0, AS 는 1. */
  as: number;
  /** 첫 시공자. */
  worker: string;
  manager: string;
  id: number;
}

/** 이름이 빈 줄은 뒤에 둔다. */
const LAST = 'ZZZ';

/** PC 표의 줄과, 표가 없는 휴대폰에서 고르는 추천 기준이 같은 차례를 쓴다. */
export function compareRowKeys(a: RowKeys, b: RowKeys): number {
  return a.as - b.as
    || (a.worker.toLowerCase() || LAST).localeCompare(b.worker.toLowerCase() || LAST)
    || (a.manager.trim() || LAST).localeCompare(b.manager.trim() || LAST)
    || a.id - b.id;
}
