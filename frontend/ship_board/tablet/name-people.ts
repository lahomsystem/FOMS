/** 이름판에 적힌 사람들. 누구를 보일지 고르고, 저장할 때마다 건수와 자수를 고친다. */
import type { Person } from '../item-workers/items';

export interface BoardPerson extends Person {
  /** 그날 쉰다. */
  off?: boolean;
  /** AS 기사. */
  as_tech?: boolean;
}

/** 사람 색은 열 가지를 돌려 쓴다. */
const COLORS = 10;

/** 열린 이름판의 사람들. */
let people: BoardPerson[] = [];

export const everyone = (): BoardPerson[] => people;

/** 요소의 속성에 적힌 목록. 없거나 깨졌으면 빈 목록이다. */
export function listIn<T>(element: Element | null, attribute: string): T[] {
  try {
    const written: unknown = JSON.parse(element?.getAttribute(attribute) || '[]');
    return Array.isArray(written) ? written : [];
  } catch {
    return [];
  }
}

export function readPeople(board: Element): void {
  people = listIn(board, 'data-ship-people');
}

export const nameOf = ({ name }: Person): string => String(name).trim();

export const isAsCell = (cell: Element): boolean => cell.getAttribute('data-is-as') === '1';

/** 시공자 칸에 지금 든 이름. */
export function cellNames(cell: Element): string[] {
  return listIn<string | null>(cell, 'data-workers').map((name) => String(name || '').trim()).filter(Boolean);
}

/** 직접 쓴 이름처럼 이름판에 없는 사람은 다음 색으로 끝에 붙인다. */
export function ensurePerson(name: string): BoardPerson {
  const known = people.find((person) => nameOf(person) === name);
  if (known) return known;
  const added = { name, count: 0, units: 0, capacity: null, over: false, off: false, color_index: people.length % COLORS + 1 };
  people.push(added);
  return added;
}

/** 외주 · 협력사 이름은 아래 묶음에 따로 보인다. AS 줄에는 그 묶음이 없으니 이미 든 이름만 여기에 남긴다. */
const inMain = (person: BoardPerson, on: readonly string[], isAs: boolean): boolean =>
  !person.sep || (isAs && on.includes(nameOf(person)));

/** 위쪽 이름 단추로 보일 사람. AS 줄은 AS 기사를 앞에 두고, 시공 줄은 이미 든 AS 기사만 보인다. */
export function shownPeople(on: readonly string[], isAs: boolean): BoardPerson[] {
  const shown = people.filter((person) => (isAs || !person.as_tech || on.includes(nameOf(person))) && inMain(person, on, isAs));
  return isAs ? [...shown.filter((person) => person.as_tech), ...shown.filter((person) => !person.as_tech)] : shown;
}

/** 줄의 자수를 우리 시공자 수로 나눠 더하거나(1) 뺀다(-1). 외주 · 협력사는 건수만 센다. */
function bump(names: readonly string[], units: number, sign: 1 | -1): void {
  const share = units / Math.max(1, names.filter((name) => !ensurePerson(name).sep).length);
  for (const name of names) {
    const person = ensurePerson(name);
    person.count = Math.max(0, person.count + sign);
    person.units = Math.max(0, person.units + sign * (person.sep ? 0 : share));
    person.over = person.capacity != null && person.units > person.capacity;
  }
}

/** 칸의 시공자가 `before` 에서 `after` 로 바뀐 만큼 사람마다의 건수와 자수를 고친다. */
export function applyCounts(cell: Element, before: readonly string[], after: readonly string[]): void {
  const units = parseFloat(cell.getAttribute('data-units') || '0') || 0;
  bump(before, units, -1);
  bump(after, units, 1);
}
