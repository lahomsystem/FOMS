/** 한국의 오늘(YYYY-MM-DD). 기기의 시간대를 따르지 않는다. 한국은 늘 UTC 보다 9시간 빠르다. */
export function koreanToday(): string {
  return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
}
