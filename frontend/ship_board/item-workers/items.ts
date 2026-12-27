/** 시공자 칸이 들고 있는 품목 자료를 읽는다. */

/** 이름판에 나오는 사람. `sep` 은 외주 · 협력사 이름에만 있다. */
export interface Person {
  name: string;
  count: number;
  units: number;
  capacity: number | null;
  over: boolean;
  color_index: number;
  sep?: string | null;
}

export interface Item {
  ref: string;
  name: string;
  /** 자수. */
  units: number;
  /** 시공자 이름. */
  who: string[];
}

/** 칸의 data-items 에 적힌 꼴: 참조, 제품 이름, 자수, 이름들. */
export type WrittenItem = [string, string, number, string[]];

export function parse(text: string | null): WrittenItem[] {
  try {
    const written: unknown = JSON.parse(text || '[]');
    return Array.isArray(written) ? written : [];
  } catch {
    return [];
  }
}

/** 자수는 소수 첫째 자리까지 적는다. */
export const fmt = (units: number): string => (Math.round(units * 10) / 10).toFixed(1);

const keyOf = (names: readonly string[]): string => names.map((name) => String(name).trim().toLowerCase()).sort().join('|');

/** 차례와 대소문자가 달라도 같은 사람들이면 참이다. */
export const sameSet = (some: readonly string[], others: readonly string[]): boolean => keyOf(some) === keyOf(others);

/** 단추를 감싼 칸. 품목 자료는 이 칸에 한 번만 적혀 있다. */
export const holder = (button: Element): HTMLElement | null => button.closest<HTMLElement>('[data-items]');

export const btns = (cell: Element): HTMLElement[] => Array.from(cell.querySelectorAll<HTMLElement>('[data-item-index]'));

export const indexOf = (button: Element): number => Number(button.getAttribute('data-item-index'));

export function itemsOf(cell: Element): Item[] {
  return parse(cell.getAttribute('data-items')).map(([ref, name, units, who]) => ({
    ref: String(ref || ''),
    name: String(name || ''),
    units: Number(units) || 0,
    who: Array.isArray(who) ? [...who] : [],
  }));
}

/** 품목마다 나눈 시공자 단추인지 본다. */
export const isItemCell = (button: Element): boolean => Boolean(holder(button)) && button.hasAttribute('data-item-index');
