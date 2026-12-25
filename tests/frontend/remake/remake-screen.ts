/**
 * 재시공 화면의 옛 스크립트와 새 스크립트를 같은 화면 · 같은 서버 답 · 같은 누르기로 따로 돌리고 견준다.
 * 누를 때마다 누른 바로 뒤와 답이 온 뒤의 화면을 찍고, 그동안 일어난 일을 차례대로 적는다.
 */
import { expect, vi } from 'vitest';
import { need } from '../support/screen';

/** [상태 번호, 본문]. 본문이 글이면 JSON 이 아닌 답이고, 'cut' 은 인터넷이 끊긴 것이다. */
export type Answer = [status: number, body: unknown] | 'cut';
export type Step = () => void | Promise<void>;
export type Log = unknown[][];

export interface Screen {
  html: string;
  old: string;
  fresh: () => Promise<unknown>;
  /** 스크립트가 묶였는지 적어 두는 전역. */
  mark?: string;
}

export interface Scene {
  answers?: Answer[];
  steps: Step[];
  /** 같은 스크립트가 두 번 실린 화면. */
  twice?: boolean;
  /** 그 화면에 함께 실리는 다른 스크립트의 함수. */
  globals?: (log: Log) => Record<string, unknown>;
}

export interface Seen {
  log: Log;
  /** 누르기마다 [바로 뒤, 답이 온 뒤]. */
  shots: unknown[][];
  /** 쓰지 않은 답. */
  left: Answer[];
}

const realTimeout = setTimeout;
const NOW = Date.UTC(2026, 11, 16, 5);

function shoot(): unknown[] {
  const fields = Array.from(document.querySelectorAll<HTMLInputElement>('input, select, textarea, button'), (node) => (
    [node.className, node.value, node.checked, node.disabled]));
  return [document.body.outerHTML, fields, document.activeElement?.outerHTML.slice(0, 90)];
}

function stubPage(screen: Screen, scene: Scene, log: Log, answers: Answer[]): void {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: NOW });
  let drawn = 0;
  vi.spyOn(Math, 'random').mockImplementation(() => { drawn += 1; return 1 / (drawn + 2); });
  vi.stubGlobal('fetch', async (url: unknown, init: RequestInit) => {
    log.push(['fetch', url, JSON.parse(JSON.stringify(init))]);
    const answer = answers.shift();
    if (!answer) throw new Error('남은 답이 없습니다');
    if (answer === 'cut') throw new TypeError('Failed to fetch');
    const [status, body] = answer;
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status });
  });
  let made = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => { made += 1; log.push(['make url', made]); return `blob:${made}`; });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { log.push(['drop url', url]); });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { log.push(['reload']); });
  vi.stubGlobal('alert', (text: unknown) => { log.push(['alert', text]); });
  for (const [name, value] of Object.entries(scene.globals?.(log) ?? {})) vi.stubGlobal(name, value);
  if (screen.mark) vi.stubGlobal(screen.mark, undefined);
}

/** 문서에 거는 듣기를 적어 두었다가, 돌려준 함수를 부르면 모두 뗀다. 다음 스크립트의 단추가 두 번 눌리지 않게 하려는 것이다. */
function watchListeners(log: Log): () => void {
  const added: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
  const reached = (event: Event): void => { log.push(['reached', event.type, event.defaultPrevented]); };
  for (const type of ['click', 'change', 'keydown', 'input']) {
    window.addEventListener(type, reached);
    added.push([window, [type, reached]]);
  }
  const original = document.addEventListener;
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((...args: unknown[]) => {
    log.push(['listen', args[0], args[2] ?? false]);
    added.push([document, args as never]);
    (original as (...all: unknown[]) => void).apply(document, args);
  });
  return () => {
    spy.mockRestore();
    added.forEach(([target, args]) => { target.removeEventListener(...args); });
  };
}

async function play(kind: 'old' | 'new', screen: Screen, scene: Scene): Promise<Seen> {
  const seen: Seen = { log: [], shots: [], left: [] };
  const answers = [...(scene.answers ?? [])];
  document.body.className = '';
  document.body.innerHTML = screen.html;
  stubPage(screen, scene, seen.log, answers);
  const removeListeners = watchListeners(seen.log);
  try {
    for (let turn = 0; turn < (scene.twice ? 2 : 1); turn += 1) {
      vi.resetModules();
      if (kind === 'old') new Function(screen.old)();
      else await screen.fresh();
    }
    for (const step of scene.steps) {
      const waited = step();
      const now = shoot();
      await waited;
      for (let turn = 0; turn < 3; turn += 1) await new Promise((resolve) => { realTimeout(resolve, 0); });
      seen.shots.push([now, shoot()]);
    }
  } finally {
    removeListeners();
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  }
  seen.left.push(...answers);
  return seen;
}

/** 옛 화면이 까닭을 `[object Object]` 로 적던 자리. 새 화면은 읽을 수 있는 글을 적으므로 그 글자만 바꿔 놓고 견준다. */
function readable(seen: Seen, reason: string): Seen {
  return JSON.parse(JSON.stringify(seen).replaceAll('[object Object]', reason)) as Seen;
}

/** 옛것과 새것이 같은지 보고, 새것이 한 일을 돌려준다. 이때 문서에는 새것이 그린 마지막 화면이 남아 있다. */
export async function same(screen: Screen, scene: Scene, reason = ''): Promise<Seen> {
  const old = await play('old', screen, scene);
  const now = await play('new', screen, scene);
  if (reason) expect(readable(now, reason)).toEqual(readable(old, reason));
  else expect(now).toEqual(old);
  expect(now.left).toEqual([]);
  return now;
}

/** 보낸 요청의 [주소, 본문]. */
export function sentOf(seen: Seen): unknown[] {
  return seen.log.filter(([kind]) => kind === 'fetch').map(([, url, init]) => {
    const { body } = init as RequestInit;
    return [url, body ? JSON.parse(body as string) : null];
  });
}

/** 띄운 글이나 한 일만 차례대로. */
export function didOf(seen: Seen, ...kinds: string[]): unknown[] {
  return seen.log.filter(([kind]) => kinds.includes(kind as string)).map(([, ...rest]) => rest.length ? rest[0] : 'done');
}

export const ok = (data: unknown = {}): Answer => [200, { success: true, data }];
export const click = (selector: string): Step => () => { need(document, selector).click(); };
export const together = (...steps: Step[]): Step => () => { steps.forEach((step) => { void step(); }); };
export const wait = (ms: number): Step => async () => { await vi.advanceTimersByTimeAsync(ms); };
export const press = (key: string): Step => () => { document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true })); };

/** 칸에 값을 적고 브라우저가 알리는 이벤트를 낸다. */
export function write(selector: string, value: string, type: 'input' | 'change' = 'input'): Step {
  return () => {
    const field = need<HTMLInputElement>(document, selector);
    field.value = value;
    field.dispatchEvent(new Event(type, { bubbles: true }));
  };
}

/** 파일 칸에서 고른다. */
export function choose(selector: string, files: File[]): Step {
  return () => {
    const input = need<HTMLInputElement>(document, selector);
    Object.defineProperty(input, 'files', { configurable: true, value: files });
    input.dispatchEvent(new Event('change', { bubbles: true }));
  };
}
