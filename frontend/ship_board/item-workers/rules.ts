/** 이름을 누르거나 품목을 체크했을 때 누가 들어가고 빠지는지 정한다. */
import type { Item, Person } from './items';
import { sameSet } from './items';

/** 한 품목에 넣을 수 있는 사람 수. */
export const MAX = 10;

/** 고르기 판에서 정해 둔 것. */
export interface Picked {
  items: Item[];
  /** 누른 품목의 자리. */
  i: number;
  /** 체크한 품목의 자리. */
  checked: number[];
  /** 다음에 누른 이름으로 통째로 바꾼다. */
  replace: boolean;
}

const isSep = (name: string, people: readonly Person[]): boolean =>
  people.some((person) => String(person.name).trim() === name && Boolean(person.sep));

/** 우리 시공자를 앞에, 외주 · 협력사 이름을 뒤에 둔다. 저마다 고른 차례는 그대로다. */
export function ourNamesFirst(names: readonly string[], people: readonly Person[]): string[] {
  return [...names.filter((name) => !isSep(name, people)), ...names.filter((name) => isSep(name, people))];
}

/** 외주 · 협력사와 우리 시공자는 한 품목에 함께 넣지 않는다. 한쪽을 넣으면 다른 쪽이 빠진다. */
export function mix(names: readonly string[], name: string, people: readonly Person[]): string[] {
  const sep = isSep(name, people);
  return [...names.filter((other) => isSep(other, people) === sep), name];
}

/** 판을 열 때 미리 체크할 품목. 첫 품목을 누르면 비어 있거나 첫 품목과 사람이 같은 품목도 함께, 그 밖에는 누른 품목만. */
export function prechecked(items: readonly Item[], i: number): number[] {
  const checked = [i];
  if (i !== 0) return checked;
  const first = items[0]?.who ?? [];
  items.forEach(({ who }, k) => {
    if (k > 0 && (!who.length || sameSet(who, first))) checked.push(k);
  });
  return checked;
}

/** 바로 위 품목과 사람이 같아 한 칸처럼 보이던 품목인지 본다. */
export function merged(items: readonly Item[], i: number): boolean {
  const here = items[i]?.who ?? [];
  const above = items[i - 1]?.who;
  return above !== undefined && here.length > 0 && sameSet(here, above);
}

/** 이름을 눌렀을 때 체크한 품목이 받을 이름. 있던 이름이면 빼고, 없던 이름이면 넣는다. `null` 은 [비우기]다. */
export function nextList(now: readonly string[], name: string | null, replace: boolean, people: readonly Person[]): string[] {
  if (name === null) return [];
  if (now.includes(name)) return now.filter((other) => other !== name);
  return replace ? [name] : mix(now, name, people);
}

/** 체크를 더한 품목에 바로 넣을 이름. 넣을 것이 없으면 `null` 이다. */
export function onAdd({ items, i, checked, replace }: Picked, added: number): string[] | null {
  const names = items[i]?.who ?? [];
  const wanted = !replace && names.length > 0 && checked.includes(i) && !sameSet(items[added]?.who ?? [], names);
  return wanted ? [...names] : null;
}

/** 품목으로 나누지 않은 칸에 이름을 더한다. AS 줄은 외주와 우리 시공자를 가리지 않는다. */
export function join(names: readonly string[], name: string, people: readonly Person[], cell: Element): string[] {
  return cell.getAttribute('data-is-as') === '1' ? [...names, name] : mix(names, name, people);
}
