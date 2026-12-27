/** 머리의 옛 스크립트와 새 스크립트를 같은 문서에 차례로 실어, 적힌 일과 화면이 같은지 본다. */
import { expect, onTestFinished, vi } from 'vitest';

export type Page = Record<string, any>;
export const page = window as unknown as Page;
export const run = (text: string): void => { new Function(text.replace(/\r\n/g, '\n'))(); };

export interface Pair {
  old: () => unknown;
  now: () => unknown;
  /** 스크립트가 window 에 걸어 두는 이름. 한 번 돌 때마다 치운다. */
  names: string[];
  /** 문서와 가짜 도구를 차린다. */
  prepare: (note: Note) => void;
}
export type Note = (...line: unknown[]) => void;
export interface Stage {
  log: unknown[][];
  note: Note;
  /** 같은 스크립트를 한 번 더 싣는다. */
  again: () => Promise<void>;
}
export type Script = (stage: Stage) => Promise<void> | void;

let undo: (() => void)[] = [];

/** 시험이 끝날 때까지만 `target` 의 값을 바꾼다. */
export function put(target: object, name: string, get: () => unknown): void {
  const before = Object.getOwnPropertyDescriptor(target, name);
  Object.defineProperty(target, name, { get, configurable: true });
  undo.push(() => {
    if (before) Object.defineProperty(target, name, before);
    else delete (target as Page)[name];
  });
}

/** 스크립트가 건 듣기를 모아 두었다가 뗀다. 떼지 않으면 옛것이 새것의 차례에도 듣는다. */
export function trackListeners(target: Document | Window): void {
  const original = target.addEventListener;
  target.addEventListener = ((type: string, listener: EventListener, options?: AddEventListenerOptions) => {
    original.call(target, type, listener, options);
    undo.push(() => target.removeEventListener(type, listener, options));
  }) as typeof target.addEventListener;
  undo.push(() => { target.addEventListener = original as typeof target.addEventListener; });
}

export function clear(names: string[]): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  [...names, 'fomsHub', 'FOMS_DEBUG'].forEach((name) => { delete page[name]; });
  localStorage.clear();
  document.head.innerHTML = '';
  document.body.innerHTML = '';
  const root = document.documentElement;
  root.getAttributeNames().forEach((name) => root.removeAttribute(name));
  vi.clearAllTimers();
}

async function play(pair: Pair, which: 'old' | 'now', script: Script, before?: () => void): Promise<unknown[][]> {
  clear(pair.names);
  const log: unknown[][] = [];
  const note: Note = (...line) => { log.push(line); };
  for (const level of ['log', 'warn', 'error'] as const) {
    vi.spyOn(console, level).mockImplementation((...words) => note(level, ...words.map((word) => (word instanceof Error ? word.name : word))));
  }
  trackListeners(document);
  trackListeners(window);
  pair.prepare(note);
  before?.();
  const again = async (): Promise<void> => {
    vi.resetModules();
    await pair[which]();
  };
  await again();
  await script({ log, note, again });
  return log;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것이 적은 것을 돌려준다. */
export async function same(pair: Pair, script: Script, before?: () => void): Promise<unknown[][]> {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  onTestFinished(() => { clear(pair.names); vi.useRealTimers(); vi.restoreAllMocks(); });
  const old = await play(pair, 'old', script, before);
  const now = await play(pair, 'now', script, before);
  expect(now).toEqual(old);
  return now;
}
