/** 숫자를 화면에 적는 꼴로 바꾼다. 서버는 원으로 주고, 화면은 만원으로 반올림해 보여 준다. */

type Amount = number | null | undefined;

export function isNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function finite(value: Amount): number {
  return isNumber(value) ? value : 0;
}

/** 원을 만원으로 반올림한다. 값이 없으면 0 이다. */
export function toMan(won: Amount): number {
  return Math.round(finite(won) / 10000);
}

/** 만원을 "2억 1,430만" · "838만" · "0" 으로 적는다. */
export function formatMan(value: number): string {
  const man = Math.round(value);
  if (man === 0) return '0';
  const sign = man < 0 ? '−' : '';
  const size = Math.abs(man);
  if (size < 10000) return `${sign}${size.toLocaleString('ko-KR')}만`;
  const rest = size % 10000;
  const eok = `${sign}${Math.floor(size / 10000)}억`;
  return rest ? `${eok} ${rest.toLocaleString('ko-KR')}만` : eok;
}

/** 좁은 축 눈금과 막대 위에 적는 짧은 꼴. 억은 소수 한 자리까지만 적는다. */
export function formatTick(man: number): string {
  if (man === 0) return '0';
  if (man < 10000) return `${man.toLocaleString('ko-KR')}만`;
  const eok = man / 10000;
  return `${Number.isInteger(eok) ? eok : eok.toFixed(1)}억`;
}

/** 원을 "4,411만원" 으로 적는다. */
export function formatWon(won: Amount): string {
  return `${formatMan(toMan(won))}원`;
}

/** 원을 단위 없이 "4,411만" 으로 적는다. 단위를 따로 붙이는 자리에 쓴다. */
export function formatWonAsMan(won: Amount): string {
  return formatMan(toMan(won));
}

/** 건수를 "1,234" 로 적는다. 값이 없으면 0 이다. */
export function formatCount(count: Amount): string {
  return finite(count).toLocaleString('ko-KR');
}

/** 전체에서 차지하는 몫(%). 전체가 없으면 0 이다. */
export function shareOf(value: number, total: number): number {
  return total > 0 ? (value / total) * 100 : 0;
}

/** 몫(%)을 "12%" · "1% 미만" 으로 적는다. */
export function roundedPercent(percent: number): string {
  return percent < 1 ? '1% 미만' : `${Math.round(percent)}%`;
}

/** 줄마다 한 값을 골라 더한다. 숫자가 아닌 값은 0 으로 친다. */
export function sumOf<T>(rows: readonly T[] | null | undefined, pick: (row: T) => Amount): number {
  return (rows ?? []).reduce((total, row) => total + finite(pick(row)), 0);
}
