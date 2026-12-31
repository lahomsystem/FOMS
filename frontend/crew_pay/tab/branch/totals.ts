/** 지사의 실측비와 운영비용을 시공자 목록과 숫자 칸에 작은 글로 알린다. */

import { make } from '../dom';
import type { Tab } from '../state';
import { numberOr0, showsSomeDays } from '../table/people';
import type { Person } from '../types';
import { won } from '../words';

/** 시공비 칸 아래의 글. 지사가 아니거나 일부 날만 볼 때는 없다. */
export function branchSmall(tab: Tab, { branch }: Person): HTMLSpanElement | null {
  if (!branch || showsSomeDays(tab)) return null;
  return make('span', 's-ip-small', `실측 ${won(branch.measure_total)} · 운영 ${won(branch.monthly_total)}`);
}

/** 시공비 숫자 칸 앞에 붙일 글. 지사인 분이 없으면 빈 글이다. */
export function branchKpiText(people: readonly Pick<Person, 'branch'>[]): string {
  const branches = people.flatMap((person) => person.branch ?? []);
  if (!branches.length) return '';
  const total = (key: 'measure_total' | 'monthly_total'): number => branches.reduce((sum, branch) => sum + numberOr0(branch[key]), 0);
  return `실측비 ${won(total('measure_total'))}원 · 운영비용 ${won(total('monthly_total'))}원 포함`;
}
