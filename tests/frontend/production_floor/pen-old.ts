/** 옛 펜 파일을 돌려, 그 파일이 창에 걸던 것을 얻는다. 창에는 남기지 않는다. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';

/** 앞 파일이 건 것을 뒤 파일이 쓰므로 차례대로 적는다. 마지막에 `name` 을 돌려준다. */
export function oldPen<T>(name: string, ...parts: string[]): T {
  for (const part of parts) new Function(readFileSync(`static/js/production/foms-production-${part}.js`, 'utf8').replace(/\r\n/g, '\n'))();
  const old = Reflect.get(window, name) as T;
  for (const key of Object.keys(window)) if (/^FomsPen/.test(key)) Reflect.deleteProperty(window, key);
  return old;
}

/** 저장소를 쓸 수 없는 기기를 흉내 낸다. `vi.unstubAllGlobals` 로 되돌린다. */
export function blockStorage(): void {
  const refuse = (): never => { throw new Error('막힘'); };
  vi.stubGlobal('localStorage', { getItem: refuse, setItem: refuse });
}

/** 같은 씨앗이면 늘 같은 수가 나온다. */
export function dice(seed: number): (limit: number) => number {
  let state = seed;
  return (limit) => {
    state = (Math.imul(state, 1103515245) + 12345) >>> 0;
    return Math.floor((state / 4294967296) * limit);
  };
}
