/** 서버가 준 숫자를 더하기만 하는 도우미. */

import type { Day } from './types';

/** 그날 직접 넣은 줄의 자수 · 시공비 · 운임 가운데 하나를 더한다. */
export function manualSum(day: Pick<Day, 'manuals'>, key: 'units' | 'work' | 'freight'): number {
  return (day.manuals ?? []).reduce((sum, line) => sum + (Number(line[key]) || 0), 0);
}
