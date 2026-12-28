/** 늘 도는 옛 스크립트와 새 스크립트를 같은 문서에 차례로 실어, 같은 일을 시키고 적힌 것이 같은지 본다. */
import { expect, vi } from 'vitest';
import watchText from '../../../static/js/runtime/foms-release-watch.js?raw';
import wideText from '../../../static/js/runtime/foms-wide-surface-recover.js?raw';
import formText from '../../../static/js/runtime/script.js?raw';

type Page = Record<string, any>;
export type Script = (player: Player) => Promise<void> | void;
interface Pair { old: () => unknown; now: () => unknown }

export const SECOND = 1000;
export const MINUTE = 60 * SECOND;
export const START = new Date('2026-12-16T14:00:00+09:00').getTime();
const NAMES = ['__FOMS_RELEASE_WATCH_BOUND', 'FOMS_RELEASE_WATCH', '__FOMS_WIDE_SURFACE_RECOVER_BOUND', 'FOMS_ERP_SHELL',
  '__fomsPointerHint', '__fomsViewportHintSync', 'bootstrap', 'fomsHub'];

export const page = window as unknown as Page;

const pair = (text: string, now: () => unknown): Pair => ({ old: () => { new Function(text)(); }, now });
export const watchPair = pair(watchText, () => import('../../../frontend/frame/runtime/release-watch'));
export const widePair = pair(wideText, () => import('../../../frontend/frame/runtime/wide-surface'));
export const formPair = pair(formText, () => import('../../../frontend/frame/runtime/common-form'));

let undo: (() => void)[] = [];

/** 시험하는 동안만 값을 바꿔 둔다. */
export function put(target: object, name: string, get: () => unknown): void {
  const before = Object.getOwnPropertyDescriptor(target, name);
  Object.defineProperty(target, name, { get, set: (value) => { put(target, name, () => value); }, configurable: true, enumerable: true });
  undo.push(() => {
    delete (target as Page)[name];
    if (before) Object.defineProperty(target, name, before);
  });
}

function trackListeners(target: Window | Document): void {
  const original = target.addEventListener;
  put(target, 'addEventListener', () => (type: string, listener: EventListener, options?: boolean | AddEventListenerOptions) => {
    original.call(target, type, listener, options);
    undo.push(() => target.removeEventListener(type, listener, options));
  });
}

export function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  NAMES.forEach((name) => { delete page[name]; });
  vi.restoreAllMocks();
  vi.clearAllTimers();
  window.sessionStorage.clear();
  document.head.innerHTML = '';
  document.body.innerHTML = '';
  document.body.className = '';
  document.documentElement.className = '';
}

/** 문서 하나와 그 문서를 연 창. */
export class Player {
  readonly log: unknown[][] = [];
  visible = 'visible';
  online = true;
  readyState = 'complete';
  /** 켜져 있는 미디어 식. */
  readonly media = new Set<string>();
  private readonly mediaListeners = new Map<string, (() => void)[]>();

  constructor() {
    put(document, 'visibilityState', () => this.visible);
    put(document, 'readyState', () => this.readyState);
    put(navigator, 'onLine', () => this.online);
    trackListeners(document);
    trackListeners(window);
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => this.mediaList(query));
    vi.spyOn(window.location, 'reload').mockImplementation(() => { this.note('새로 읽음', this.mark()); });
    for (const name of ['info', 'warn'] as const) {
      vi.spyOn(console, name).mockImplementation((...words) => { this.note(name, ...words.map(String)); });
    }
  }

  note(...words: unknown[]): void {
    this.log.push([(Date.now() - START) / SECOND, ...words]);
  }

  /** 새로 읽기를 되풀이하지 않으려고 남긴 표식. */
  mark(): unknown {
    return { ...window.sessionStorage };
  }

  async pass(ms: number): Promise<void> {
    await vi.advanceTimersByTimeAsync(ms);
  }

  fire(target: EventTarget, type: string, more: object = {}): void {
    target.dispatchEvent(Object.assign(new Event(type, { bubbles: true }), more));
  }

  setMedia(query: string, on: boolean): void {
    if (on) this.media.add(query);
    else this.media.delete(query);
    (this.mediaListeners.get(query) ?? []).forEach((listener) => listener());
  }

  private mediaList(query: string): MediaQueryList {
    const { media, mediaListeners } = this;
    return {
      get matches() { return media.has(query); },
      addEventListener: (_type: string, listener: () => void) => {
        mediaListeners.set(query, [...(mediaListeners.get(query) ?? []), listener]);
      },
    } as unknown as MediaQueryList;
  }
}

async function play(script: Script, load: () => unknown, before: Script): Promise<Player> {
  clear();
  vi.resetModules();
  vi.setSystemTime(START);
  const player = new Player();
  await before(player);
  await load();
  await script(player);
  player.note('남은 표식', player.mark());
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 똑같은지 보고, 새것이 적은 것을 돌려준다. */
export async function sameLog(scripts: Pair, before: Script, script: Script): Promise<unknown[][]> {
  const old = await play(script, scripts.old, before);
  const now = await play(script, scripts.now, before);
  expect(now.log).toEqual(old.log);
  return now.log;
}

export const words = (log: unknown[][]): unknown[] => log.map((line) => line[1]);

export function useFakeClock(): void {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date'] });
}
