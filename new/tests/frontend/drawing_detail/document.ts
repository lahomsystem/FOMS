/** 같은 장면을 옛 스크립트와 새 엔트리로 한 번씩 돌려 남은 것을 견주는 도구. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { nextTurn } from '../support/turn';

export type Side = '옛' | '새';

type Listening = [target: EventTarget, args: Parameters<EventTarget['addEventListener']>];

export const hung = window as unknown as Record<string, unknown>;

export function runOldFile(path: string): void {
  (new Function(readFileSync(`static/js/${path}.js`, 'utf8')) as () => void)();
}

/** 밀려 있던 답과 화면 갱신이 모두 끝나기를 기다린다. 가짜 시계를 쓰는 장면에서도 기다릴 수 있다. */
export async function calm(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

/** 문서와 창에 건 것을 모두 적어 두었다가 거둔다. 장면이 바뀌어도 앞 장면의 스크립트가 함께 움직이지 않게 한다. */
function trackListeners(): () => void {
  const listening: Listening[] = [];
  [document, window].forEach((target) => {
    const add = target.addEventListener.bind(target) as EventTarget['addEventListener'];
    vi.spyOn(target as EventTarget, 'addEventListener').mockImplementation((...args) => {
      listening.push([target, args]);
      add(...args);
    });
  });
  return () => listening.forEach(([target, args]) => target.removeEventListener(...args));
}

/** 빈 문서에서 장면을 돌리고, 끝나면 문서와 이름을 처음으로 되돌린다. */
async function alone<T>(names: string[], scene: () => Promise<T>): Promise<T> {
  const forget = (): void => names.concat('fomsHub').forEach((name) => { delete hung[name]; });
  forget();
  document.head.innerHTML = '';
  document.body.innerHTML = '';
  document.documentElement.className = '';
  const stopListening = trackListeners();
  try {
    return await scene();
  } finally {
    stopListening();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
    forget();
  }
}

/** 장면을 옛것과 새것으로 돌려 적은 것이 같은지 본다. 새것이 적은 것을 돌려주므로 시험은 뜻까지 확인한다. */
export async function same<T>(names: string[], scene: (side: Side) => Promise<T>): Promise<T> {
  const old = await alone(names, () => scene('옛'));
  const now = await alone(names, () => scene('새'));
  expect(now).toEqual(old);
  return now;
}

/** 씨앗이 같으면 늘 같은 차례로 나오는 0 이상 1 미만의 수. */
export function dice(seed: number): () => number {
  let state = seed;
  return () => {
    state = (state * 1664525 + 1013904223) % 4294967296;
    return state / 4294967296;
  };
}

export function pickOne<T>(roll: () => number, from: readonly T[]): T {
  return from[Math.floor(roll() * from.length)] as T;
}
