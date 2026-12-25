/** 옛 알림 창 스크립트와 새 것을 같은 문서에 차례로 실어, 같은 일을 시켰을 때 적힌 것이 같은지 본다. */
import { expect, onTestFinished, vi } from 'vitest';
import panelText from '../../../static/js/foms/mobile-notification.js?raw';
import writeText from '../../../static/js/foms/notification-write.js?raw';
import oldTemplate from '../../../templates/partials/shared/erp_mobile_notification_panel.html?raw';
import newTemplate from '../../../templates/alerts/panel.html?raw';
import { plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

export type Notice = Record<string, unknown>;
type Answer = () => Response | Promise<Response>;
type Script = (player: Player) => Promise<void>;
type Listener = (count: number) => void;

const BELLS = `
  <button data-foms-notif-open aria-expanded="false" id="bell"><i>종</i><span data-foms-notif-badge hidden>0</span></button>
  <button data-foms-notif-open aria-expanded="false" id="rail-bell"><span data-foms-notif-badge hidden>0</span></button>
  <a id="elsewhere" href="#">다른 곳</a>`;

const LEFTOVERS = ['FOMSNotificationWrite', 'FOMSNotificationCenter', '__FOMS_MOBILE_NOTIF_BOUND', 'FOMSNotificationBadge', 'bootstrap', 'fomsShowToast'];
const page = window as unknown as Record<string, any>;

/** 줄바꿈과 들여쓰기만 다른 것은 같은 화면으로 본다. */
function screenOf(): string {
  return document.body.innerHTML.replace(/<!--[\s\S]*?-->/g, '').replace(/>\s+</g, '><').replace(/\s*\n\s*/g, '');
}

/** 문서 하나. 요청, 옮겨 간 곳, 배지에 시킨 일과 그때그때의 화면을 적는다. */
export class Player {
  readonly log: unknown[] = [];
  /** 다음 요청부터 차례로 줄 답. */
  readonly answers: Answer[] = [];
  readonly listeners = new Map<string, Listener>();
  count = 3;

  async fetch(url: string, init: RequestInit): Promise<Response> {
    this.log.push(['보냄', url, init.method, init.credentials, [...new Headers(init.headers).entries()], Object.keys(init).sort()]);
    const answer = this.answers.shift();
    if (!answer) throw new Error(`답을 정하지 않은 요청입니다: ${url}`);
    return answer();
  }

  note(word: string): void {
    this.log.push([word, screenOf()]);
  }

  async settle(word: string): Promise<void> {
    for (let i = 0; i < 5; i += 1) await nextTurn();
    this.note(word);
  }

  find(selector: string): HTMLElement {
    const node = document.querySelector<HTMLElement>(selector);
    if (!node) throw new Error(`${selector} 이(가) 없습니다.`);
    return node;
  }

  /** 누르고, 답이 오기 전과 온 뒤의 화면을 적는다. */
  async click(selector: string): Promise<void> {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    this.find(selector).dispatchEvent(event);
    this.note(`${selector} 누른 바로 뒤 · 막음 ${event.defaultPrevented}`);
    await this.settle(`${selector} 누름`);
  }

  /** 받은 알림을 정해 두고 종을 눌러 연다. */
  async open(notifications: unknown): Promise<void> {
    this.answers.push(list(notifications));
    await this.click('#bell');
  }
}

export function answer(body: unknown, status = 200): Answer {
  return () => new Response(JSON.stringify(body), { status });
}

export const list = (notifications: unknown): Answer => answer({ success: true, notifications });
export const done = answer({ success: true });
export const cut: Answer = () => { throw new TypeError('Failed to fetch'); };

export async function loadOld(): Promise<void> {
  for (const text of [writeText, panelText]) new Function(text.replace(/\r\n/g, '\n'))();
}

export async function loadNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/alerts/write_main');
  await import('../../../frontend/alerts/panel_main');
}

let undo: (() => void)[] = [];

function trackListeners(): void {
  const original = document.addEventListener;
  document.addEventListener = ((type: string, listener: EventListener, options?: boolean) => {
    original.call(document, type, listener, options);
    undo.push(() => document.removeEventListener(type, listener, options));
  }) as typeof document.addEventListener;
  undo.push(() => { document.addEventListener = original; });
}

function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  LEFTOVERS.forEach((name) => { delete page[name]; });
  document.body.innerHTML = '';
}

/** 부트스트랩의 아래 창. 열리고 닫힌 것만 흉내 낸다. */
function offcanvasOf(player: Player): unknown {
  return {
    getOrCreateInstance: (sheet: HTMLElement) => ({
      show: () => { player.log.push(['창 열기']); sheet.classList.add('show'); },
      hide: () => {
        player.log.push(['창 닫기']);
        sheet.classList.remove('show');
        sheet.dispatchEvent(new Event('hidden.bs.offcanvas'));
      },
    }),
  };
}

function badgeOf(player: Player): unknown {
  return {
    getCount: () => player.count,
    refresh: (options: unknown) => { player.log.push(['배지 다시 묻기', options]); },
    subscribe: (name: string, listener: Listener) => {
      player.log.push(['배지 구독', name]);
      player.listeners.set(name, listener);
      listener(player.count);
    },
  };
}

function prepare(player: Player): void {
  page.bootstrap = { Offcanvas: offcanvasOf(player) };
  page.FOMSNotificationBadge = badgeOf(player);
  page.fomsShowToast = (text: string) => { player.log.push(['알림 글', text]); };
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => player.fetch(url, init));
  vi.stubGlobal('confirm', (text: string) => { player.log.push(['물음', text]); return true; });
  page.happyDOM.settings.navigation.disableChildPageNavigation = true; // 링크를 눌러도 인터넷으로 나가지 않는다.
  vi.stubGlobal('alert', (text: string) => { player.log.push(['경고 창', text]); });
  vi.spyOn(console, 'error').mockImplementation((...words) => { player.log.push(['오류 기록', ...words.map(String)]); });
  vi.spyOn(window.location, 'assign').mockImplementation((url) => { player.log.push(['옮겨 감', String(url)]); });
}

/** 셸처럼 나중에 걸린 듣는 이. 창 안에서 끝낸 누름은 여기까지 오지 않아야 한다. */
function listenLikeShell(player: Player): void {
  document.addEventListener('click', () => { player.log.push(['셸이 받음']); }, true);
  document.addEventListener('foms:notif-list-rendered', () => { player.log.push(['다 그렸다는 신호']); });
}

export interface Setup {
  /** 스크립트를 싣기 전에 바꿔 둘 것. */
  before?: (page: Record<string, any>, player: Player) => void;
  load?: () => Promise<void>;
  template?: string;
}

export async function play(script: Script, { before, load = loadNew, template = newTemplate }: Setup): Promise<Player> {
  clear();
  trackListeners();
  document.body.innerHTML = BELLS + plainHtml(template);
  const player = new Player();
  prepare(player);
  before?.(page, player);
  await load();
  listenLikeShell(player);
  await player.settle('실은 뒤');
  await script(player);
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것을 돌려준다. 배포하는 순간처럼 섞인 짝도 본다. */
export async function same(script: Script, before?: Setup['before']): Promise<Player> {
  onTestFinished(() => { clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
  const old = await play(script, { before, load: loadOld, template: oldTemplate });
  const now = await play(script, { before });
  expect(now.log).toEqual(old.log);
  const newOnOld = await play(script, { before, template: oldTemplate });
  expect(newOnOld.log).toEqual(old.log);
  const oldOnNew = await play(script, { before, load: loadOld });
  expect(oldOnNew.log).toEqual(old.log);
  return now;
}

/** 적힌 것 가운데 그 낱말로 시작하는 것만. */
export function noted(player: Player, word: string): unknown[] {
  return player.log.filter((line) => (line as unknown[])[0] === word);
}
