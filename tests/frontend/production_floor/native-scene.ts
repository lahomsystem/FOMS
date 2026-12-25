/** 가짜 태블릿 앱을 두고 옛 다리와 새 다리에서 같은 일을 시켜, 앱으로 보낸 글과 판에 남은 것과 요청을 견준다. */
import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import type { Magnifier } from '../../../frontend/production_floor/pen/native-board';
import type { PenTouch } from '../../../frontend/production_floor/lib/pen-links';
import type { Ink } from '../../../frontend/production_floor/pen/types';
import { nextTurn } from '../support/turn';

export type Log = unknown[][];
type Kind = 'old' | 'new';
/** 서버의 답. 'cut' 은 끊김, 'odd' 는 읽을 수 없는 답이다. */
export type Answer = { status: number; body: unknown } | 'cut' | 'odd';

export interface Desk {
  ink: Ink;
  stage: HTMLElement;
  log: Log;
  touch: PenTouch;
  /** 앱이 웹으로 보내는 글. */
  say: (message: unknown) => void;
}
export type Step = (desk: Desk) => unknown;

export interface Scene {
  steps: Step[];
  /** null 이면 앱이 없는 브라우저다. */
  app?: object | null;
  answers?: Answer[];
  objects?: unknown[];
  /** 쓰는 화면을 먼저 받은 뒤에 다리를 받는다. */
  bridgeLast?: boolean;
  /** 판을 열지 않는다. */
  noBoard?: boolean;
  before?: () => void;
}

export interface Shot {
  stage: string;
  page: string;
  state: { ready: boolean; open: boolean; lock: boolean; objs: { type: string; points: number[]; stroke: string; strokeWidth: number }[] | null } | null;
}

const NAMES = ['FomsPenWhite', 'FomsPenErase', 'FomsPenTouch', 'FomsPenLive', 'FomsPenStat', 'FomsPenInk', 'FomsPenNative', 'FomsPenRec', 'FomsPenMag', 'FomsTabletApp', 'FomsTabletNative', 'fomsHub', 'fomsMutationFetch', 'fomsWriteFetch', 'fomsCsrfToken'];
export const old = window as unknown as Record<string, any>;

const PAGE = `<div data-pp-viewer><header data-pp-pbar><button data-pp-pen-native="/n.js" data-pp-pen-rec="/r.js"></button>
  <div data-pp-pedit hidden></div><div data-pp-pask hidden></div></header><div id="stage"><img></div><input id="text" hidden></div>`;

/** 쓰는 층과 그림 칸이 놓인 자리. */
export const places = { svg: [100.04, 50, 739, 500], stage: [120, 40, 700, 400] };
let frames: (() => void)[] = [];

export const runOld = (...parts: string[]): void => parts.forEach((part) => {
  new Function(readFileSync(`static/js/production/foms-production-${part}.js`, 'utf8').replace(/\r\n/g, '\n'))();
});

function stubBrowser(): void {
  frames = [];
  Object.assign(places, { svg: [100.04, 50, 739, 500], stage: [120, 40, 700, 400] });
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(() => new Proxy({}, { get: () => () => undefined, set: () => true }) as never);
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function box(this: Element) {
    const [left = 0, top = 0, width = 0, height = 0] = this.tagName.toLowerCase() === 'svg' ? places.svg : places.stage;
    return { left, top, width, height, right: left + width, bottom: top + height } as DOMRect;
  });
  vi.stubGlobal('requestAnimationFrame', (tick: () => void) => frames.push(tick));
  vi.stubGlobal('cancelAnimationFrame', () => undefined);
  vi.stubGlobal('devicePixelRatio', 1.5);
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
}

function stubServer(log: Log, answers: Answer[]): void {
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    log.push(['요청', url, options]);
    const answer = answers.shift() ?? { status: 200, body: { success: true } };
    if (answer === 'cut') throw new Error('끊김');
    if (answer === 'odd') return new Response('<html>', { status: 502 });
    return new Response(JSON.stringify(answer.body), { status: answer.status });
  });
}

async function startBridge(kind: Kind): Promise<void> {
  if (kind === 'old') runOld('pen-rec', 'pen-native');
  else (await import('../../../frontend/production_floor/pen/native')).startNative();
}

/** 쓰는 화면을 받는다. 새것은 다리와 다른 묶음이라 모듈도 따로 돈다. */
async function getPen(kind: Kind): Promise<{ create: (opts: object) => Ink; touch: PenTouch }> {
  if (kind === 'old') {
    runOld('pen-white', 'pen-erase', 'pen-touch', 'pen-live', 'pen-ink');
    return { create: old.FomsPenInk.create, touch: old.FomsPenTouch };
  }
  vi.resetModules();
  const { startTouch } = await import('../../../frontend/production_floor/pen/touch');
  const { createInk } = await import('../../../frontend/production_floor/pen/ink');
  startTouch();
  return { create: createInk as never, touch: old.fomsHub.offered.get('FomsPenTouch') };
}

function lay(objects: unknown[], log: Log, create: (opts: object) => Ink): Ink {
  const stage = document.querySelector('#stage') as HTMLElement;
  const img = stage.querySelector('img') as HTMLImageElement;
  for (const [name, value] of Object.entries({ complete: true, naturalWidth: 2956, naturalHeight: 2000 })) Object.defineProperty(img, name, { value });
  stage.setPointerCapture = () => undefined;
  const ink = create({ stage, img, text: document.querySelector('#text'), onChange: () => log.push(['바뀜']), onLimit: () => log.push(['한도']) });
  void ink.mount(objects);
  return ink;
}

const bridge = (): { state: () => Shot['state'] } | undefined => old.fomsHub?.offered.get('FomsPenNative') ?? old.FomsPenNative;

const shoot = (): Shot => ({
  stage: document.querySelector('#stage')?.innerHTML ?? '', page: document.querySelector('[data-pp-viewer]')?.innerHTML ?? '', state: bridge()?.state() ?? null,
});

export function clearPen(): void {
  for (const name of NAMES) Reflect.deleteProperty(window, name);
}

export async function play(kind: Kind, scene: Scene): Promise<{ log: Log; shots: Shot[] }> {
  const log: Log = [];
  const shots: Shot[] = [];
  localStorage.clear();
  clearPen();
  vi.resetModules();
  stubBrowser();
  stubServer(log, [...scene.answers ?? []]);
  document.body.innerHTML = PAGE;
  if (scene.app !== null) old.FomsTabletApp = scene.app ?? { proto: 1, app: '0.4.3' };
  old.FomsTabletNative = { postMessage: (text: string) => log.push(['앱으로', text]) };
  try {
    scene.before?.();
    if (!scene.bridgeLast) await startBridge(kind);
    const pen = await getPen(kind);
    if (scene.bridgeLast) await startBridge(kind);
    // 옛 다리는 `create` 를 감싸 바꾸므로 다리를 받은 뒤에 다시 찾는다.
    const create = kind === 'old' ? old.FomsPenInk.create : pen.create;
    const ink = scene.noBoard ? null as never : lay(scene.objects ?? [], log, create);
    const say = (message: unknown): void => { old.FomsTabletApp?.recv?.(message); };
    const desk: Desk = { ink, stage: document.querySelector('#stage') as HTMLElement, log, touch: pen.touch, say };
    await nextTurn();
    for (const step of scene.steps) {
      await step(desk);
      await nextTurn();
      shots.push(shoot());
    }
  } finally {
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    clearPen();
  }
  return { log, shots };
}

/** 옛것과 새것이 같은지 보고 새것이 한 일을 돌려준다. */
export async function same(scene: Scene): Promise<{ log: Log; shots: Shot[] }> {
  const before = await play('old', scene);
  const after = await play('new', scene);
  expect(after).toEqual(before);
  return after;
}

export const toApp = ({ log }: { log: Log }): any[] => log.filter(([what]) => what === '앱으로').map(([, text]) => JSON.parse(text as string));
export const requests = ({ log }: { log: Log }): { url: string; body: any; headers: any }[] => log.filter(([what]) => what === '요청')
  .map(([, url, options]) => ({ url: url as string, headers: (options as RequestInit).headers, body: (options as RequestInit).body && JSON.parse((options as RequestInit).body as string) }));
export const last = <T>(list: T[]): T => list[list.length - 1] as T;

// 직원과 앱이 하는 일

export const say = (message: unknown): Step => (desk) => desk.say(message);
export const ready = (more: object = {}): Step => say({ t: 'ready', proto: 1, app: '0.4.3', ...more });
export const enable: Step = ({ ink }) => {
  (document.querySelector('[data-pp-pedit]') as HTMLElement).hidden = false;
  ink.enable(true);
};
export const wait = (ms: number): Step => () => vi.advanceTimersByTimeAsync(ms);
/** 화면을 한 번 그린다. */
export const frame: Step = () => {
  const due = frames;
  frames = [];
  due.forEach((tick) => tick());
};
export const ask = (shown: boolean): Step => () => { (document.querySelector('[data-pp-pask]') as HTMLElement).hidden = !shown; };
export const place = (more: Partial<typeof places>): Step => () => { Object.assign(places, more); };

/** 돋보기를 흉내 낸다. `view` 를 null 로 주면 꺼진 것이다. */
export const magnify = (view: ReturnType<Magnifier['view']>): Step => ({ log }) => {
  old.FomsPenMag = { view: () => view, width: (width: number) => width / 4, feed: (...sent: unknown[]) => log.push(['돋보기로', ...sent]) };
};
