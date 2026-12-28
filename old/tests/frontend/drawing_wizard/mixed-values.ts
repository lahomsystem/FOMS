/** 견주기에 쓸 값을 많이 지어낸다. 부를 때마다 같은 차례로 나온다. */

/** 키 차례는 물론 없는 값과 숫자 아닌 값까지 가려 적는다. */
export function exact(value: unknown): string {
  return JSON.stringify(value, (_key, one: unknown) => {
    if (one === undefined) return '(없음)';
    return typeof one === 'number' && (!isFinite(one) || Object.is(one, -0)) ? `(${Object.is(one, -0) ? '-0' : one})` : one;
  });
}

export interface Mixer {
  pick<T>(from: readonly T[]): T;
  /** 칸마다 후보에서 하나를 고른다. 셋에 하나는 칸을 아예 두지 않는다. */
  build(fields: Record<string, readonly unknown[]>): Record<string, unknown>;
  many<T>(most: number, make: () => T): T[];
}

export function mixer(seed: number): Mixer {
  let at = seed;
  const next = (below: number): number => { at = (at * 48271) % 2147483647; return at % below; };
  const pick = <T>(from: readonly T[]): T => from[next(from.length)] as T;
  return {
    pick,
    build: (fields) => Object.fromEntries(
      Object.entries(fields).filter(() => next(3) > 0).map(([key, from]) => [key, structuredClone(pick(from))]),
    ),
    many: (most, make) => Array.from({ length: next(most + 1) }, make),
  };
}
