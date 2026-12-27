/** 값을 채우는 동안 기다리는 일이 언제 도는지 본다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

interface Node {
  on(name: 'unhandledRejection', hear: (reason: unknown) => void): void;
  off(name: 'unhandledRejection', hear: (reason: unknown) => void): void;
}

let done: string[] = [];
let fill: typeof import('../../../frontend/order_edit/shared/first-fill');

beforeEach(async () => {
  vi.useFakeTimers();
  vi.resetModules();
  fill = await import('../../../frontend/order_edit/shared/first-fill');
  done = [];
});
afterEach(() => { vi.useRealTimers(); });

const wait = (name: string) => fill.afterFirstFill(() => { done.push(name); });

it('채우는 중이 아니면 그 자리에서 한다', () => {
  wait('바로');
  expect(done).toEqual(['바로']);
});

it('채우는 중이면 끝난 뒤에 차례대로 하고, 다 끝난 뒤에는 다시 바로 한다', async () => {
  let finish = (): void => undefined;
  fill.rememberFirstFill(new Promise((resolve) => { finish = resolve; }));
  wait('하나');
  wait('둘');
  await vi.advanceTimersByTimeAsync(900);
  expect(done).toEqual([]);
  finish();
  await vi.advanceTimersByTimeAsync(0);
  expect(done).toEqual(['하나', '둘']);
  wait('셋');
  expect(done).toEqual(['하나', '둘', '셋']);
});

it('가려진 탭처럼 끝나지 않으면 1초만 기다린다', async () => {
  fill.rememberFirstFill(new Promise(() => undefined));
  wait('그래도 함');
  await vi.advanceTimersByTimeAsync(999);
  expect(done).toEqual([]);
  await vi.advanceTimersByTimeAsync(1);
  expect(done).toEqual(['그래도 함']);
});

it('채우지 못해도 하고, 못 채운 까닭은 숨기지 않는다', async () => {
  const lost: unknown[] = [];
  const hear = (reason: unknown): void => { lost.push(reason); };
  const node = (globalThis as unknown as { process: Node }).process;
  node.on('unhandledRejection', hear);
  try {
    fill.rememberFirstFill(Promise.reject(new Error('끊김')));
    wait('그래도 함');
    await vi.advanceTimersByTimeAsync(0);
    vi.useRealTimers();
    await new Promise((resolve) => { setTimeout(resolve, 5); });
    expect(done).toEqual(['그래도 함']);
    expect(lost.map(String)).toContain('Error: 끊김');
  } finally {
    node.off('unhandledRejection', hear);
  }
});
