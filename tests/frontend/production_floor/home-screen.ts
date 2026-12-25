/**
 * 생산 첫 화면과 작업 시트에서 옛 스크립트와 새 스크립트를 같은 화면 · 같은 답 · 같은 누르기로 따로 돌리고 견준다.
 * 화면은 `pages/` 에 있다. 견줄 자료로 띄운 서버에서 받은 것이라 직원이 보는 화면과 짜임이 같다.
 */
import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { need } from '../support/screen';
import { type Answer, type Browser, type Log, stubBrowser, watchEvents, watchGlobals } from './browser';

export { plain } from './browser';
export type { Answer } from './browser';

export type Step = () => unknown;

export interface Scene extends Partial<Browser> {
  /** `pages/<이름>.html`. */
  page: string;
  /** 새것으로 바꿔 돌릴 옛 스크립트 이름(`parts-viewer` 꼴)과, 새 모듈을 불러 시작하는 함수. */
  swap: Record<string, () => Promise<unknown>>;
  /** 돌릴 옛 스크립트. 비우면 그 화면이 싣는 것을 모두 차례대로 돌린다. */
  scripts?: string[];
  steps: Step[];
  /** 화면을 붙인 뒤, 스크립트가 돌기 전에 할 일. 칸의 크기나 없는 전역 함수를 정한다. `log` 에 적으면 함께 견준다. */
  before?: (log: Log) => void;
}

interface Shot {
  html: string;
  fields: unknown[];
  focus: string;
}

export interface Seen {
  /** 보낸 요청 · 알림 · 주소 이동 · 문서에 쏜 사건 · 오류. 일어난 차례대로다. */
  log: Log;
  /** 스크립트가 돈 뒤, 그다음부터 누르기마다 [바로 뒤, 답이 온 뒤]. */
  shots: [Shot, Shot][];
  /** 쓰지 않은 답. */
  left: Answer[];
}

const HERE = 'tests/frontend/production_floor/pages';
const realTimeout = setTimeout;
const texts = new Map<string, string>();

function read(path: string): string {
  const text = texts.get(path) ?? readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
  texts.set(path, text);
  return text;
}

function pathOf(script: string): string {
  return `static/js/${script.includes('/') ? script : `production/foms-production-${script}.js`}`;
}

/** 시작했다는 표시와 빈 class 는 보이는 것도 동작도 아니라 견주지 않는다. */
function shoot(): Shot {
  const html = document.body.innerHTML.replace(/ data-started[\w-]*=""/g, '').replace(/ class=""/g, '');
  const fields = Array.from(document.querySelectorAll<HTMLInputElement>('input, select, textarea, button'), (node) => (
    [node.value, node.checked, node.disabled, node.hidden]));
  return { html, fields, focus: document.activeElement?.outerHTML.slice(0, 120) ?? '' };
}

function mount(page: string): void {
  document.body.innerHTML = read(`${HERE}/${page}.html`);
  const words = document.querySelector('[data-foms-prod-words]');
  words?.setAttribute('data-foms-prod-words', JSON.stringify(JSON.parse(read(`${HERE}/words.json`))));
}

export async function settle(): Promise<void> {
  for (let turn = 0; turn < 4; turn += 1) await new Promise((resolve) => { realTimeout(resolve, 0); });
}

/** 옛 스크립트가 섞여 도는 동안에는 새것이 내놓은 이름을 옛 자리에서도 찾게 한다. */
function shareNames(): void {
  vi.doMock('../../../frontend/shell/hub', async (load) => {
    const real = await load<typeof import('../../../frontend/shell/hub')>();
    return { ...real, offer: (name: string, value: unknown) => real.offer(name, value, { forOldScripts: true }) };
  });
}

async function run(scene: Scene, kind: 'old' | 'new', log: Log): Promise<void> {
  const all = JSON.parse(read(`${HERE}/scripts.json`)) as Record<string, string[]>;
  const scripts = scene.scripts ?? all[scene.page] ?? [];
  const missing = Object.keys(scene.swap).filter((name) => !scripts.includes(name));
  if (missing.length) throw new Error(`이 화면이 싣지 않는 스크립트입니다: ${missing.join(', ')}`);
  for (const name of scripts) {
    const start = kind === 'new' ? scene.swap[name] : undefined;
    try {
      if (start) await start();
      else new Function(read(pathOf(name)))();
    } catch (error) {
      log.push(['error', name, String(error)]);
    }
  }
}

export async function play(kind: 'old' | 'new', scene: Scene): Promise<Seen> {
  const seen: Seen = { log: [], shots: [], left: [...scene.answers ?? []] };
  mount(scene.page);
  const removeGlobals = watchGlobals();
  stubBrowser({ ...scene, answers: seen.left }, seen.log);
  const removeEvents = watchEvents(seen.log);
  vi.resetModules();
  shareNames();
  try {
    scene.before?.(seen.log);
    for (const step of [() => run(scene, kind, seen.log), ...scene.steps]) {
      const waited = step();
      const now = shoot();
      await waited;
      await settle();
      seen.shots.push([now, shoot()]);
    }
  } finally {
    removeEvents();
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    removeGlobals();
  }
  return seen;
}

/** 옛것과 새것이 같은지 보고, 새것이 한 일을 돌려준다. 문서에는 새것이 그린 마지막 화면이 남는다. */
export async function same(scene: Scene): Promise<Seen> {
  const old = await play('old', scene);
  const now = await play('new', scene);
  expect(now.log).toEqual(old.log);
  // 첫 장은 스크립트가 도는 중간이라 견주지 않는다. 다 돈 뒤부터 본다.
  expect(now.shots.map(([soon, later], index) => (index ? [soon, later] : [later]))).toEqual(
    old.shots.map(([soon, later], index) => (index ? [soon, later] : [later])));
  expect(now.left).toEqual([]);
  return now;
}

/** 보낸 요청의 [방법, 주소, 본문]. */
export function sentOf(seen: Seen): unknown[] {
  return seen.log.filter(([kind]) => String(kind).endsWith('etch')).map(([, url, init]) => {
    const { method, body } = (init ?? {}) as { method?: string; body?: unknown };
    return [method ?? 'GET', url, typeof body === 'string' ? JSON.parse(body) : body ?? null];
  });
}

/** 누르기마다 화면이 바뀌었는지. 아무 일도 하지 않는 시험이 통과하는 것을 막는 데 쓴다. */
export function changed(seen: Seen): boolean[] {
  return seen.shots.slice(1).map(([, later], index) => later.html !== seen.shots[index]?.[1].html);
}

// 서버 답

export const ok = (data: unknown): Answer => [200, { success: true, data }];
export const refuse = (error: unknown = '못 합니다', status = 409): Answer => [status, { success: false, error }];

// 직원이 하는 일

export const click = (selector: string, nth = 0): Step => () => {
  const node = document.querySelectorAll<HTMLElement>(selector)[nth];
  if (!node) throw new Error(`화면에 ${selector} ${nth + 1}번째가 없습니다.`);
  node.click();
};
/** 답을 기다리지 않고 잇달아 한다. */
export const together = (...steps: Step[]): Step => () => { steps.forEach((step) => { step(); }); };
export const wait = (ms: number): Step => async () => { await vi.advanceTimersByTimeAsync(ms); };
export const key = (name: string, selector = 'body'): Step => () => {
  need(document, selector).dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
};
export const fire = (target: () => EventTarget, make: () => Event): Step => () => { target().dispatchEvent(make()); };
export const type = (selector: string, value: string): Step => () => {
  const field = need<HTMLInputElement>(document, selector);
  field.value = value;
  field.dispatchEvent(new Event('input', { bubbles: true }));
  field.dispatchEvent(new Event('change', { bubbles: true }));
};
