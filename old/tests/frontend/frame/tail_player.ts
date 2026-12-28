/** 옛 틀의 꼬리에 있던 스크립트와 새 스크립트를 같은 문서에 차례로 실어, 같은 일을 시키고 적힌 것이 같은지 본다. */
import { expect, vi } from 'vitest';
import windowHtml from '../../../templates/frame/scripts/blueprint_window.html?raw';
import htmxLayout from '../../../templates/partials/shared/htmx_layout.html?raw';
import layoutScripts from '../../../templates/partials/shared/layout_scripts.html?raw';
import alpineStore from '../../../static/js/foms/alpine-store.js?raw';
import { plainHtml } from '../support/screen';

type Page = Record<string, any>;
export type Script = (player: Player) => Promise<void> | void;
export interface Pair { old: (user: User) => void; now: () => Promise<unknown> }
export interface User { role: string; signedIn: boolean }

export const START = new Date('2026-12-16T14:00:00+09:00').getTime();
export const page = window as unknown as Page;

const NAMES = ['openBlueprintViewer', 'downloadBlueprint', 'escapeHtml', 'FOMSNotificationBadge', 'loadGlobalNotificationBadge', 'loadGlobalNotifications',
  'toggleGlobalMineOnly', 'fomsShowToast', 'fomsFlashToast', 'MY_ROLE', '__FOMS_ALPINE_STORE_BOUND', '__FOMS_ALPINE_FLASH_BOUND',
  'bootstrap', 'Alpine', 'htmx', 'FOMS_ERP_MINE_ONLY', 'fomsHub', 'fomsUiZoom'];

const inlineScripts = (html: string): string[] => Array.from(html.matchAll(/<script(?![^>]*\ssrc=)[^>]*>([\s\S]*?)<\/script>/g), (found) => found[1] ?? '');

function oldScript(having: string, html = layoutScripts): string {
  const [text, ...more] = inlineScripts(html).filter((one) => one.includes(having));
  if (!text || more.length) throw new Error(`옛 틀에서 ${having} 가 든 스크립트를 하나로 고르지 못했습니다.`);
  return text;
}

/** 줄 안 스크립트의 함수는 저절로 window 에 걸리지만 `new Function` 안에서는 그렇지 않아 따로 건다. */
function run(text: string, globals: string[] = []): void {
  new Function(`${text}\n;Object.assign(window, { ${globals.join(', ')} });`)();
}

const signedInText = "{{ 'true' if current_user else 'false' }}";
const roleText = "{{ (current_user.role if current_user is defined and current_user else '')|tojson }}";

function fill(text: string, jinja: string, value: string): string {
  if (!text.includes(jinja)) throw new Error(`옛 스크립트에 ${jinja} 가 없습니다.`);
  return text.replace(jinja, value);
}

export const tailPair: Pair = {
  old: ({ role, signedIn }) => {
    run(fill(oldScript('window.MY_ROLE'), roleText, JSON.stringify(role)));
    run(oldScript('blueprintZoom'), ['downloadBlueprint']);
    run(fill(oldScript('POLL_INTERVAL_MS'), signedInText, String(signedIn)),
      ['loadGlobalNotificationBadge', 'loadGlobalNotifications', 'toggleGlobalMineOnly', 'escapeHtml']);
    // 옛 단추에는 onclick="downloadBlueprint()" 가 적혀 있었다.
    document.getElementById('blueprint-download-btn')?.addEventListener('click', () => page.downloadBlueprint());
  },
  now: () => import('../../../frontend/frame/tail/main'),
};
export const toastPair: Pair = { old: () => { run(alpineStore); }, now: () => import('../../../frontend/frame/tail/toast_main') };
export const htmxPair: Pair = { old: () => { run(oldScript('htmx', htmxLayout)); }, now: () => import('../../../frontend/frame/tail/htmx-settings') };

let undo: (() => void)[] = [];

/** 시험하는 동안만 값을 바꿔 둔다. */
export function put(target: object, name: string, value: unknown): void {
  const before = Object.getOwnPropertyDescriptor(target, name);
  Object.defineProperty(target, name, { value, writable: true, configurable: true, enumerable: true });
  undo.push(() => {
    delete (target as Page)[name];
    if (before) Object.defineProperty(target, name, before);
  });
}

function trackListeners(target: EventTarget): void {
  const original = target.addEventListener;
  put(target, 'addEventListener', (type: string, listener: EventListener, options?: AddEventListenerOptions) => {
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
  document.documentElement.removeAttribute('data-foms-ui-zoom');
  document.body.innerHTML = '';
}

/** 문서 하나와 그 문서를 연 사람. */
export class Player {
  readonly log: unknown[][] = [];
  readonly user: User = { role: 'STAFF', signedIn: true };

  constructor() {
    trackListeners(document);
    trackListeners(window);
    trackListeners(document.body);
    put(window, 'alert', (text: string) => { this.note('알림', text); });
    put(document, 'readyState', 'interactive');
    vi.spyOn(window.location, 'reload').mockImplementation(() => { this.note('새로 읽음', { ...window.sessionStorage }); });
    vi.spyOn(window, 'scrollTo').mockImplementation(((x: number, y: number) => { this.note('내려감', x, y); }) as typeof window.scrollTo);
    vi.spyOn(console, 'error').mockImplementation((...words) => { this.note('오류', ...words.map(String)); });
  }

  note(...words: unknown[]): void {
    this.log.push([Date.now() - START, ...words]);
  }

  /** 시계를 돌리며 밀린 일을 마친다. */
  async pass(ms = 0): Promise<void> {
    await vi.advanceTimersByTimeAsync(ms);
  }

  fire(target: EventTarget, type: string, more: object = {}): Event {
    const event = Object.assign(new Event(type, { bubbles: true, cancelable: true }), more);
    target.dispatchEvent(event);
    return event;
  }

  /** 문서를 다 읽었다. */
  ready(): void {
    this.fire(document, 'DOMContentLoaded');
  }
}

function drawPage(player: Player): void {
  const user = document.createElement('div');
  user.id = 'frame-user';
  user.dataset.role = player.user.role;
  user.dataset.signedIn = player.user.signedIn ? '1' : '0';
  document.body.insertAdjacentHTML('beforeend', plainHtml(windowHtml));
  document.body.append(user);
}

async function play(load: (player: Player) => unknown, before: Script, script: Script): Promise<Player> {
  clear();
  vi.resetModules();
  vi.setSystemTime(START);
  const player = new Player();
  await before(player);
  drawPage(player);
  await load(player);
  await script(player);
  player.note('남은 저장', JSON.parse(JSON.stringify(window.sessionStorage)));
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 똑같은지 보고, 새것이 적은 것을 시각 없이 돌려준다. */
export async function same(pair: Pair, before: Script, script: Script): Promise<unknown[][]> {
  const old = await play((player) => pair.old(player.user), before, script);
  const now = await play(pair.now, before, script);
  expect(now.log).toEqual(old.log);
  return now.log.map(([, ...words]) => words);
}

/** 뒤에서 몇 번째 줄. */
export const last = (log: unknown[][], nth = 1): unknown[] | undefined => log[log.length - nth];

export function useFakeClock(): void {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'requestAnimationFrame'] });
}
