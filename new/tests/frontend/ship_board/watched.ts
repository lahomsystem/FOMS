/** 옛것과 새것에 같은 일을 시키며, 한 걸음마다 화면을 찍고 브라우저에 부탁한 일을 적는다. */
import { afterEach, beforeEach, expect, vi } from 'vitest';
import type { Outcome, Scene } from '../support/shipment-both-ways';
import { bothWays } from '../support/shipment-both-ways';
import { settled } from '../support/screen';

/** 직원이 한 일과 그때마다 남은 것. */
export class Watch {
  /** 걸음마다의 화면. */
  readonly steps: string[] = [];
  /** 새로 열기 · 물음 창 · 알림처럼 화면 밖에서 일어난 일. */
  readonly calls: unknown[][] = [];

  constructor(readonly root: HTMLElement) {}

  note(...call: unknown[]): void {
    this.calls.push(call);
  }

  async step(act?: () => void): Promise<void> {
    act?.();
    await settled();
    this.steps.push(document.body.innerHTML);
  }

  /** 시간을 흘려보낸 뒤 화면을 찍는다. */
  async wait(ms: number): Promise<void> {
    await vi.advanceTimersByTimeAsync(ms);
    await this.step();
  }

  find<T extends HTMLElement = HTMLElement>(selector: string): T {
    const found = document.querySelector<T>(selector);
    if (!found) throw new Error(`화면에 없습니다: ${selector}`);
    return found;
  }

  press(selector: string): Promise<void> {
    return this.step(() => this.find(selector).click());
  }
}

export interface Seen extends Outcome {
  steps: string[];
  calls: unknown[][];
}

interface WatchedScene extends Omit<Scene, 'act'> {
  act: (watch: Watch) => Promise<void>;
  /** 직원이 물음 창에서 고른 답. */
  confirms?: boolean;
}

/** 보낸 요청의 머리글까지 적는다. 저장 열쇠는 누를 때마다 다르므로 앞머리만 남긴다. */
function writeDownFetch(watch: Watch): void {
  const send = window.fetch;
  vi.stubGlobal('fetch', (input: string, init: RequestInit = {}) => {
    const headers = Object.entries((init.headers ?? {}) as Record<string, string>)
      .map(([name, value]) => [name, name === 'Idempotency-Key' ? value.split('-')[0] : value]);
    watch.note('fetch', input, init.method, init.credentials, Boolean(init.keepalive), Object.fromEntries(headers), init.body);
    return send(input, init);
  });
}

function writeDownBrowser(watch: Watch, confirms: boolean): void {
  vi.spyOn(window.location, 'reload').mockImplementation(() => watch.note('reload'));
  vi.spyOn(window, 'open').mockImplementation((...call) => { watch.note('open', ...call); return null; });
  vi.stubGlobal('confirm', (text: string) => { watch.note('confirm', text); return confirms; });
  vi.stubGlobal('alert', (text: string) => watch.note('alert', text));
  vi.stubGlobal('fomsShowToast', (...call: unknown[]) => watch.note('toast', ...call));
  Element.prototype.scrollIntoView = function scrolled(this: Element, how) { watch.note('scroll', this.id || this.outerHTML, how); };
}

export async function watched({ act, confirms = true, ...scene }: WatchedScene): Promise<{ before: Seen; after: Seen }> {
  const watches: Watch[] = [];
  const both = await bothWays({
    ...scene,
    act: async (root) => {
      const watch = new Watch(root);
      watches.push(watch);
      writeDownFetch(watch);
      writeDownBrowser(watch, confirms);
      await watch.step();
      await act(watch);
    },
  });
  const seen = (outcome: Outcome, watch: Watch | undefined): Seen => ({ ...outcome, steps: watch?.steps ?? [], calls: watch?.calls ?? [] });
  return { before: seen(both.before, watches[0]), after: seen(both.after, watches[1]) };
}

/** 옛것과 같은지 보고, 새것에서 본 것을 돌려준다. */
export async function sameAsOld(scene: WatchedScene): Promise<Seen> {
  const { before, after } = await watched(scene);
  expect(after).toEqual(before);
  return after;
}

/** 옛것과 일부러 다르게 한 곳에서, 새것에서 본 것만 돌려준다. */
export async function onlyNew(scene: WatchedScene): Promise<Seen> {
  return (await watched(scene)).after;
}

/** 시계를 손으로 돌린다. 그냥 두면 제 빠르기로 간다. */
export function useHandClock(): void {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], shouldAdvanceTime: true, advanceTimeDelta: 1 });
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
  });
  afterEach(() => {
    Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });
}
