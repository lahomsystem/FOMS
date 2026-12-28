/** 태블릿 작업 화면의 기간 셈과, 보일 집이 없을 때의 글. */

const DAY_MS = 86400000;

const EMPTY_TITLES: Record<string, string> = {
  today: '오늘 시공 일정이 없습니다',
  tomorrow: '내일 시공 일정이 없습니다',
  week: '이번 주 시공 일정이 없습니다',
};
const EMPTY_ALL = '표시할 시공 건이 없습니다';

/** 기간마다 며칠 뒤부터 며칠 뒤까지인지. */
const SPANS: Record<string, readonly [number, number]> = { today: [0, 0], tomorrow: [1, 1], week: [0, 6] };

/** 날짜 글자(YYYY-MM-DD)를 날수로 바꾼다. 비었거나 날짜가 아니면 null. */
export function dayCount(text: string | null): number | null {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec((text ?? '').trim());
  if (!parts) return null;
  const [year = 0, month = 0, day = 0] = parts.slice(1).map(Number);
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  return Math.floor(Date.UTC(year, month - 1, day) / DAY_MS);
}

/** 그 날이 고른 기간에 드는지. '전체'는 지난 날과 날짜 없는 집까지 모두 보인다. */
export function matchesRange(date: string | null, range: string, today: number | null): boolean {
  if (range === 'all') return true;
  const day = dayCount(date);
  const span = SPANS[range];
  if (today === null || day === null || !span) return false;
  return day >= today + span[0] && day <= today + span[1];
}

export function emptyTitle(range: string): string {
  return EMPTY_TITLES[range] ?? EMPTY_ALL;
}

/** 다른 기간의 이름과 집 수. 날짜가 없는 집도 센다. */
function countRanges(dates: (string | null)[], range: string, today: number): [string, number][] {
  const inRange = (name: string): number => (name === range ? 0 : dates.filter((date) => matchesRange(date, name, today)).length);
  return [
    ['오늘', inRange('today')],
    ['내일', inRange('tomorrow')],
    ['주간', inRange('week')],
    ['일정 미정', dates.filter((date) => dayCount(date) === null).length],
  ];
}

/** 고른 기간에는 없지만 다른 기간에 몇 건 있는지 알려 준다. */
export function emptyHint(dates: (string | null)[], range: string, today: number | null): string {
  if (today === null) return '';
  return countRanges(dates, range, today).filter(([, count]) => count > 0).map(([name, count]) => `${name} ${count}건`).join(' · ');
}
