/** 도면에 쓰는 판을 옛것과 새것으로 한 번씩 만들어 같은 펜 사건을 주고, 그린 것과 기록을 견준다. */
import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import type { Ink, InkOptions } from '../../../frontend/production_floor/pen/types';

export type Log = unknown[];

export interface Desk {
  ink: Ink;
  stage: HTMLElement;
  text: HTMLInputElement;
  log: Log;
  statLine: () => string;
}
export type Step = (desk: Desk) => unknown;

export interface Scene {
  steps: Step[];
  objects?: unknown;
  note?: { base_w?: unknown; base_h?: unknown } | null;
  opts?: Partial<InkOptions>;
  /** 그림의 원본 크기. 0 이면 아직 뜨지 않은 그림이다. */
  picture?: [number, number];
  /** 캔버스에 그리지 못하는 기기. */
  noPaper?: boolean;
  before?: () => void;
}

interface Shot {
  stage: string;
  text: string;
  objects: unknown;
  marks: unknown[];
}

const OLD = ['white', 'erase', 'touch', 'live', 'ink'];
const GLOBALS = ['FomsPenWhite', 'FomsPenErase', 'FomsPenTouch', 'FomsPenLive', 'FomsPenStat', 'FomsPenInk'];
const old = window as unknown as Record<string, any>;

let clock = 0;
let frames: ((at: number) => void)[] = [];

/** 캔버스에 한 일을 부른 차례대로 적는다. 한 번 부를 때마다 0.25ms 가 걸린다고 친다. */
function stubPaper(log: Log, missing: boolean): void {
  const names = new Map<unknown, string>();
  const nameOf = (value: unknown): unknown => names.get(value) ?? value;
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(function paper(this: HTMLCanvasElement) {
    const name = `캔버스${names.size}`;
    names.set(this, name);
    log.push([name, '열기']);
    if (missing) return null;
    return new Proxy({}, {
      get: (_, key) => (...args: unknown[]) => { clock += 0.25; log.push([name, key, ...args.map(nameOf)]); },
      set: (_, key, value) => { log.push([name, `${String(key)}=`, value]); return true; },
    }) as never;
  });
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation(function blob(this: HTMLCanvasElement, done, type) {
    log.push([nameOf(this), 'toBlob', this.width, this.height, type]);
    done(new Blob(['그림'], { type }));
  });
}

/** 쓰는 층은 기록 좌표의 반 크기로 (100, 50)에 놓이고, 캔버스는 판 전체를 덮는다. */
function stubBrowser(log: Log, missing: boolean): void {
  clock = 1000;
  frames = [];
  stubPaper(log, missing);
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function box(this: Element) {
    const [left, top, width, height] = this.tagName.toLowerCase() === 'svg' ? [100, 50, 739, 500] : [0, 0, 1000, 700];
    return { left, top, width, height } as DOMRect;
  });
  vi.stubGlobal('performance', { now: () => clock });
  vi.stubGlobal('requestAnimationFrame', (tick: (at: number) => void) => frames.push(tick));
  vi.stubGlobal('cancelAnimationFrame', () => { frames = []; });
  vi.stubGlobal('devicePixelRatio', 1.5);
}

function build(scene: Scene, log: Log): { stage: HTMLElement; text: HTMLInputElement; opts: InkOptions } {
  document.body.innerHTML = '<div id="stage"><img style="transform: scale(2)"></div><input id="text" hidden>';
  const stage = document.querySelector<HTMLElement>('#stage') as HTMLElement;
  const img = stage.querySelector('img') as HTMLImageElement;
  const text = document.querySelector<HTMLInputElement>('#text') as HTMLInputElement;
  const [naturalWidth, naturalHeight] = scene.picture ?? [2956, 2000];
  const sizes = { naturalWidth, naturalHeight, complete: naturalWidth > 0, offsetLeft: 7, offsetTop: 8, offsetWidth: 739, offsetHeight: 500 };
  for (const [name, value] of Object.entries(sizes)) Object.defineProperty(img, name, { value, configurable: true });
  stage.setPointerCapture = (id) => { log.push(['붙잡기', id]); if (id === 99) throw new Error('이미 떨어짐'); };
  return { stage, text, opts: { stage, img, text, onChange: () => log.push('바뀜'), onLimit: () => log.push('한도'), ...scene.opts } };
}

async function make(kind: 'old' | 'new', opts: InkOptions): Promise<Pick<Desk, 'ink' | 'statLine'>> {
  for (const name of GLOBALS) delete old[name];
  if (kind === 'new') {
    vi.resetModules();
    const { createInk } = await import('../../../frontend/production_floor/pen/ink');
    const { statLine } = await import('../../../frontend/production_floor/pen/live');
    return { ink: createInk(opts), statLine };
  }
  for (const name of OLD) {
    const source = readFileSync(`static/js/production/foms-production-pen-${name}.js`, 'utf8').replace(/\r\n/g, '\n');
    new Function(source)();
  }
  return { ink: old.FomsPenInk.create(opts), statLine: old.FomsPenStat.line };
}

function shoot({ ink, stage, text, statLine }: Desk): Shot {
  return {
    stage: stage.innerHTML, text: `${text.outerHTML} ${text.value} ${document.activeElement === text}`, objects: ink.objects(),
    marks: [ink.canUndo(), ink.canRedo(), ink.dirty(), ink.inking(), ink.base(), ink.get('color'), ink.get('width'), ink.get('eraser'), statLine()],
  };
}

export async function play(kind: 'old' | 'new', scene: Scene): Promise<{ log: Log; shots: Shot[] }> {
  const log: Log = [];
  const shots: Shot[] = [];
  localStorage.clear();
  stubBrowser(log, scene.noPaper ?? false);
  try {
    scene.before?.();
    const { opts, stage, text } = build(scene, log);
    const desk: Desk = { ...await make(kind, opts), stage, text, log };
    const mounted = desk.ink.mount(scene.objects ?? [], scene.note).then((yes) => log.push(['얹음', yes]));
    if (scene.picture?.[0] !== 0) await mounted;
    desk.ink.enable(true);
    shots.push(shoot(desk));
    for (const step of scene.steps) {
      await step(desk);
      shots.push(shoot(desk));
    }
    log.push(['남은 것', { ...localStorage }]);
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    for (const name of GLOBALS) delete old[name];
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

// 직원이 하는 일

type Values = Record<string, unknown>;

/** 펜 사건 하나. 진짜 사건처럼 쓰는 층에서 생겨 판으로 올라간다. */
export const pen = (type: string, x: number, y: number, more: Values = {}): Step => ({ stage, log }) => {
  clock += 4;
  const event = new Event(`pointer${type}`, { bubbles: true, cancelable: true });
  const values = { pointerId: 1, pointerType: 'pen', button: type === 'move' ? -1 : 0, buttons: type === 'up' ? 0 : 1, pressure: 0.5, clientX: x, clientY: y, timeStamp: clock - 1, ...more };
  for (const [name, value] of Object.entries(values)) Object.defineProperty(event, name, { value, configurable: true });
  (stage.querySelector('svg') ?? stage).dispatchEvent(event);
  log.push([type, event.defaultPrevented]);
};
export const down = (x: number, y: number, more?: Values): Step => pen('down', x, y, more);
export const move = (x: number, y: number, more?: Values): Step => pen('move', x, y, more);
export const up = (x = 0, y = 0, more?: Values): Step => pen('up', x, y, more);
/** 여러 점을 지나며 선 하나를 쓴다. */
export const stroke = (...points: [number, number][]): Step[] => {
  const [first = [0, 0], ...rest] = points;
  return [down(...first), ...rest.map((point) => move(...point)), up()];
};
export const at = (x: number, y: number, after = 0): object => ({ clientX: x, clientY: y, timeStamp: clock + after });
export const choose = (name: 'tool' | 'color' | 'width' | 'eraser' | 'wmode', value: string | number): Step => ({ ink }) => ink.set(name, value);
/** 다음 프레임을 `ms` 뒤에 그린다. */
export const frame = (ms: number): Step => () => {
  clock += ms;
  const due = frames;
  frames = [];
  due.forEach((tick) => tick(clock));
};
