/** 옛 급한 알림 스크립트 셋과 새 것을 같은 문서에 차례로 실어, 같은 일을 시켰을 때 적힌 것이 같은지 본다. */
import { expect, onTestFinished, vi } from 'vitest';
import alertText from '../../../static/js/foms/foms-urgent-alert.js?raw';
import keysText from '../../../static/js/foms/foms-urgent-keytrap.js?raw';
import soundText from '../../../static/js/foms/urgent-sound.js?raw';
import { nextTurn } from '../support/turn';
import { FakeAudio, FakeChannel } from './urgent_fakes';

type Answer = () => Response | Promise<Response>;
type Page = Record<string, any>;
export type Script = (player: Player) => Promise<void> | void;
export type Before = (page: Page, player: Player) => void;

const NAMES = ['FOMSUrgentAlert', 'FOMSUrgentKeyTrap', 'FOMSUrgentSound', 'triggerUrgentBriefingAlert',
  'FOMSNotificationWrite', 'FOMSNotificationBadge', 'fomsCsrfToken', 'FOMS_DEBUG'];
const SCREEN = `
  <button id="behind">뒤 화면 단추</button>
  <button id="floor" data-foms-urgent-sound-toggle><i>소리</i></button>
  <button id="try" data-foms-urgent-sound-test>시험</button>
  <p id="status" data-foms-urgent-sound-status></p>`;
export const page = window as unknown as Page;
const OK = '.foms-urgent-alert__btn';

/** 문서 하나. 요청, 신호, 소리 장치에 시킨 일과 그때그때의 화면을 적는다. */
export class Player {
  readonly log: unknown[] = [];
  readonly answers: Answer[] = [];
  readonly channels: FakeChannel[] = [];
  readonly audios: FakeAudio[] = [];
  readonly worker = new EventTarget();
  /** 새로 만드는 소리 장치의 처음 모습. */
  audioState = 'suspended';
  /** 멈춘 소리 장치를 깨울 때 일어날 일. */
  resume: (audio: FakeAudio) => Promise<void> = async (audio) => { audio.become('running'); };

  get alert(): any { return page.FOMSUrgentAlert; }
  get sound(): any { return page.FOMSUrgentSound; }
  get audio(): FakeAudio { return this.audios[this.audios.length - 1]!; }

  async fetch(url: string, init: RequestInit): Promise<Response> {
    this.log.push(['보냄', url, init]);
    const answer = this.answers.shift();
    if (!answer) throw new Error(`답을 정하지 않은 요청입니다: ${url}`);
    return answer();
  }

  note(word: string): void {
    this.log.push([word, document.body.innerHTML, document.activeElement?.className || document.activeElement?.id, this.sound?.state()]);
  }

  async settle(word: string): Promise<void> {
    for (let i = 0; i < 6; i += 1) await nextTurn();
    this.note(word);
  }

  async click(selector: string): Promise<void> {
    document.querySelector<HTMLElement>(selector)!.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
    this.note(`${selector} 누른 바로 뒤`);
    await this.settle(`${selector} 누름`);
  }

  confirm(...answers: Answer[]): Promise<void> {
    this.answers.push(...answers);
    return this.click(OK);
  }

  /** 뒤 화면까지 간 키와 막힌 키를 적는다. */
  press(selector: string, key: string, type = 'keydown'): void {
    const event = new KeyboardEvent(type, { key, bubbles: true, cancelable: true });
    document.querySelector(selector)!.dispatchEvent(event);
    this.note(`${selector} 에서 ${type} ${key} · 막음 ${event.defaultPrevented}`);
  }

  async wait(ms: number): Promise<void> {
    vi.advanceTimersByTime(ms);
    await this.settle(`${ms} 지남`);
  }
}

export const answer = (body: unknown, status = 200): Answer => () => new Response(JSON.stringify(body), { status });
export const none = answer({ success: true, data: { items: [] } });
export const waiting = (...items: unknown[]): Answer => answer({ success: true, data: { items } });
export const done = answer({ success: true });
export const cut: Answer = () => { throw new TypeError('Failed to fetch'); };

export function loadOld(): void {
  for (const text of [soundText, keysText, alertText]) new Function(text.replace(/\r\n/g, '\n'))();
}

export async function loadNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/alerts/urgent_main');
}

let undo: (() => void)[] = [];

function trackListeners(target: Document | Window): void {
  const original = target.addEventListener;
  target.addEventListener = ((type: string, listener: EventListener, options?: boolean) => {
    original.call(target, type, listener, options);
    undo.push(() => target.removeEventListener(type, listener, options));
  }) as typeof target.addEventListener;
  undo.push(() => { target.addEventListener = original as typeof target.addEventListener; });
}

function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  vi.clearAllTimers(); // 앞 판의 되풀이 소리가 다음 판에서 울리지 않게 한다.
  NAMES.forEach((name) => { delete page[name]; });
  document.body.innerHTML = '';
}

function prepare(player: Player): void {
  vi.setSystemTime(new Date('2026-12-16T14:00:00+09:00'));
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => player.fetch(url, init));
  vi.stubGlobal('BroadcastChannel', function make(name: string) { return new FakeChannel(name, player); });
  vi.stubGlobal('AudioContext', function make() { return new FakeAudio(player); });
  Object.defineProperty(navigator, 'serviceWorker', { value: player.worker, configurable: true });
  page.FOMSNotificationBadge = { refresh: (options: unknown) => { player.log.push(['배지', options]); } };
  vi.spyOn(console, 'warn').mockImplementation((...words) => { player.log.push(['경고 기록', ...words.map(String)]); });
  vi.spyOn(window.location, 'assign').mockImplementation((url) => { player.log.push(['옮겨 감', String(url)]); });
}

/** 다른 스크립트가 듣는 신호와, 뒤 화면까지 새어 나온 누름과 키를 적는다. */
function listen(player: Player): void {
  for (const name of ['foms:urgent-shown', 'foms:urgent-acked', 'foms:urgent-sound-state']) {
    document.addEventListener(name, (event) => { player.log.push([name, (event as CustomEvent).detail]); });
  }
  for (const name of ['click', 'keydown', 'keypress', 'keyup']) document.addEventListener(name, () => { player.log.push(['뒤 화면이 받음', name]); });
}

export async function play(script: Script, load: () => unknown, before?: Before): Promise<Player> {
  clear();
  trackListeners(document);
  trackListeners(window);
  document.body.innerHTML = SCREEN;
  const player = new Player();
  prepare(player);
  listen(player);
  player.answers.push(none);
  before?.(page, player);
  await load();
  await player.settle('실은 뒤');
  await script(player);
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것을 돌려준다. */
export async function same(script: Script, before?: Before): Promise<Player> {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  onTestFinished(() => { clear(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
  const old = await play(script, loadOld, before);
  const now = await play(script, loadNew, before);
  expect(now.log).toEqual(old.log);
  return now;
}

/** 적힌 것 가운데 그 낱말로 시작하는 것만. */
export function noted(player: Player, word: string): unknown[][] {
  return (player.log as unknown[][]).filter((line) => line[0] === word);
}

export const titleNow = (): string | undefined => document.querySelector('.foms-urgent-alert__title')?.textContent ?? undefined;
