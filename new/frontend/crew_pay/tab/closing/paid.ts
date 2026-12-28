/** 마감한 달에 돈을 드렸는지 가린다. */

import type { Tab } from '../state';
import type { Person } from '../types';

export function isPaid({ paid, status }: Person): boolean {
  return !!paid || status === 'PAID';
}

/** 명세는 있는데 아직 돈을 드리지 않은 기사님. */
export function unpaidPeople({ state }: Tab): Person[] {
  return (state.data?.people ?? []).filter((person) => person.statement_id && !isPaid(person));
}
