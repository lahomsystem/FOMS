/** 화면 틀이 적어 둔 조회 기간을 읽는 일. */

const RANGE = /^(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})$/;

/** 기간 줄에서 고른 첫날과 끝날. 고른 기간이 없으면 null 이다. */
export function chosenRange(shell: Element | null): { from: string; to: string } | null {
  const [, from, to] = RANGE.exec(shell?.getAttribute('data-settlement-date-range') ?? '') ?? [];
  return from && to ? { from, to } : null;
}
