/** 알림 보내기 화면과 PC 종 시험이 함께 쓰는 도우미: 옛 스크립트와 새 스크립트에 같은 일을 시켜, 적힌 것이 같은지 본다. */
import { expect, onTestFinished, vi } from 'vitest';
import bellText from '../../../static/js/orders/dashboard-notifications.js?raw';
import statusText from '../../../static/js/admin/push-subscription-status.js?raw';
import oldSendPage from '../../../templates/admin/notifications_send.html?raw';
import newSendPage from '../../../templates/alerts/send.html?raw';
import { need, plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

type Answer = () => Response | Promise<Response>;
type Script = (player: Player) => Promise<void> | void;

export const page = window as unknown as Record<string, any>;
const NAMES = ['FOMSNotificationWrite', 'FOMSNotificationBadge', '__FOMS_PUSH_STATUS_TABLE_BOUND', 'notificationPanelOpen',
  'renderNotificationBadge', 'loadNotificationBadge', 'loadNotifications', 'toggleNotificationPanel', 'handleNotificationClick',
  'markAllNotificationsRead', 'formatNotificationTime', 'escapeHtml'];
const SCRIPT = /<script[\s\S]*?<\/script>/g;
const BELL = `
  <button id="notification-btn"><i id="bell-icon"></i><span id="notification-badge"></span></button>
  <div id="notification-panel"><div id="notification-list"></div><button id="inside">안</button></div>
  <button id="outside">밖</button>`;

/** 옛것과 새것 한 벌. */
export interface Screen {
  old: { html: string; load: () => unknown };
  now: { html: string; load: () => Promise<unknown> };
}

const lines = (text: string): string => text.replace(/\r\n/g, '\n');
/** 화면이 바로 싣는 스크립트처럼 돌린다. 함수 선언이 `window` 에 걸린다. */
const runInPage = (text: string): void => { (0, eval)(lines(text)); };
const bodyOf = (template: string): string => plainHtml(template).replace(SCRIPT, '').replace(/<!--[\s\S]*?-->/g, '').trim();
const inlineScript = lines(oldSendPage).match(/<script>\n([\s\S]*?)<\/script>/)![1]!;

export const SEND: Screen = {
  old: { html: bodyOf(oldSendPage), load: () => { runInPage(inlineScript); runInPage(statusText); } },
  now: { html: bodyOf(newSendPage), load: () => import('../../../frontend/alerts/send_main') },
};
export const PC_BELL: Screen = {
  old: { html: BELL, load: () => runInPage(bellText) },
  now: { html: BELL, load: () => import('../../../frontend/alerts/pc_bell_main') },
};

/** 문서 하나. 요청과 그때그때의 화면을 적는다. */
export class Player {
  readonly log: unknown[] = [];
  /** 주소마다 차례로 줄 답. 정하지 않은 주소는 연결이 안 된다. */
  readonly answers: Record<string, Answer[]> = {};
  badgeListener: (count: number) => void = () => undefined;

  reply(url: string, ...answers: Answer[]): this {
    (this.answers[url] ??= []).push(...answers);
    return this;
  }

  async fetch(from: string, url: string, init?: RequestInit): Promise<Response> {
    this.log.push([from, url, init]);
    const next = this.answers[url]?.shift();
    if (!next) throw new TypeError('Failed to fetch');
    return next();
  }

  note(word: string): void {
    const fields = [...document.querySelectorAll<HTMLInputElement>('input, textarea, select')]
      .map((field) => [field.id, field.value, field.checked, field.disabled]);
    this.log.push([word, document.body.innerHTML.replace(/>\s+</g, '><'), fields, page.notificationPanelOpen]);
  }

  async settle(word: string): Promise<void> {
    for (let i = 0; i < 6; i += 1) await nextTurn();
    this.note(word);
  }

  async fire(selector: string, event: Event): Promise<void> {
    need(document, selector).dispatchEvent(event);
    this.note(`${selector} ${event.type} 바로 뒤 · 막음 ${event.defaultPrevented}`);
    await this.settle(`${selector} ${event.type}`);
  }

  click(selector: string): Promise<void> {
    return this.fire(selector, new MouseEvent('click', { bubbles: true, cancelable: true }));
  }

  /** `window` 에 걸린 이름을 `onclick` 처럼 부른다. */
  async call(name: string, ...args: unknown[]): Promise<void> {
    page[name](...args);
    await this.settle(name);
  }

  /** 적힌 것 가운데 그 낱말로 시작하는 것만. */
  noted(word: string): unknown[][] {
    return (this.log as unknown[][]).filter((line) => line[0] === word).map((line) => line.slice(1));
  }
}

export const answer = (body: unknown, status = 200): Answer => () => new Response(JSON.stringify(body), {
  status, headers: { 'content-type': 'application/json' },
});

let undo: (() => void)[] = [];

function trackListeners(target: Document | HTMLElement): void {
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
  NAMES.forEach((name) => { delete page[name]; });
  document.body.innerHTML = '';
}

function prepare(player: Player): void {
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => player.fetch('요청', url, init));
  vi.stubGlobal('alert', (text: string) => { player.log.push(['경고 창', text]); });
  page.FOMSNotificationWrite = { fetch: (url: string, init?: RequestInit) => player.fetch('적는 요청', url, init) };
  page.FOMSNotificationBadge = {
    refresh: (options: unknown) => { player.log.push(['배지 다시 묻기', options]); },
    subscribe: (name: string, listener: (count: number) => void) => { player.log.push(['배지 구독', name]); player.badgeListener = listener; },
    startPolling: () => { player.log.push(['배지 되풀이 묻기']); },
  };
  vi.spyOn(console, 'error').mockImplementation((...words) => { player.log.push(['오류 기록', String(words[0]), (words[1] as Error)?.name]); });
  vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { player.log.push(['옮겨 감', String(url)]); });
}

async function play(side: Screen['old'] | Screen['now'], script: Script, before?: Script): Promise<Player> {
  clear();
  vi.resetModules();
  trackListeners(document);
  trackListeners(document.body);
  document.body.innerHTML = side.html;
  const player = new Player();
  prepare(player);
  await before?.(player);
  await side.load();
  await player.settle('실은 뒤');
  await script(player);
  vi.restoreAllMocks();
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것을 돌려준다. `before` 는 스크립트가 돌기 전에 할 일이다. */
export async function same(screen: Screen, script: Script, before?: Script): Promise<Player> {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-12-16T14:00:00') });
  onTestFinished(() => { clear(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
  const old = await play(screen.old, script, before);
  const now = await play(screen.now, script, before);
  expect(now.log).toEqual(old.log);
  return now;
}
