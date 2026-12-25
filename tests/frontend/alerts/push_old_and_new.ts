/** 옛 스크립트와 새 스크립트를 같은 문서에 차례로 실어, 기기 알림과 탭 맞추기에서 적힌 것이 같은지 본다. */
import { expect, onTestFinished, vi } from 'vitest';
import syncText from '../../../static/js/foms/foms-alert-sync.js?raw';
import pushText from '../../../static/js/foms/mobile-push.js?raw';
import panelTemplate from '../../../templates/alerts/panel.html?raw';
import { plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

type Answer = () => Response | Promise<Response>;
type Page = Record<string, any>;
export type Script = (player: Player) => Promise<void> | void;
export type Before = (player: Player) => void;

const NAMES = ['__FOMS_MOBILE_PUSH_BOUND', 'FOMSAlertSync', 'FOMSDrawingAlert', 'FOMSNotificationWrite', 'FOMSNotificationBadge',
  'fomsRegisterServiceWorker', 'fomsShowToast', 'PushManager', 'Notification', 'BroadcastChannel'];
export const page = window as unknown as Page;

export const UA = {
  iphone: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1',
  iphoneChrome: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0 Mobile/15E148 Safari/604.1',
  iphoneFirefox: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/127.0 Mobile/15E148 Safari/605.1.15',
  mac: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15',
  android: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36',
  samsung: 'Mozilla/5.0 (Linux; Android 14; SM-S921N) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36',
  edge: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0',
  firefox: 'Mozilla/5.0 (X11; Linux x86_64; rv:127.0) Gecko/20100101 Firefox/127.0',
  none: '',
};

/** 문서 하나와 그 문서를 연 기기. 시킨 일과 그때그때의 화면을 적는다. */
export class Player {
  readonly log: unknown[] = [];
  readonly answers: Answer[] = [];
  /** 앞의 답이 떨어지면 상태를 묻는 요청에 늘 주는 답. */
  state: Record<string, unknown> = { web_push_enabled: true, vapid_configured: true, subscription_active: false };
  ua = UA.android;
  touch = 5;
  platform = 'Linux armv8l';
  standalone = false;
  supported = true;
  permission = 'default';
  asked: string | Error = 'granted';
  subscribed = false;
  unsubscribeFails = false;
  worker = true;
  target: string | null = '1';
  readyState = 'complete';
  visible = 'visible';
  channel: { onmessage?: (event: unknown) => void } | null = null;

  async fetch(url: string, init: RequestInit): Promise<Response> {
    this.log.push(['보냄', url, init]);
    const answer = this.answers.shift();
    if (answer) return answer();
    if (url.endsWith('/mobile-state')) return ok(this.state)();
    throw new Error(`답을 정하지 않은 요청입니다: ${url}`);
  }

  subscription(): object {
    return {
      endpoint: 'https://push.example/1',
      toJSON: () => ({ endpoint: 'https://push.example/1', expirationTime: null, keys: { p256dh: '가', auth: '나', more: '다' } }),
      unsubscribe: async () => {
        this.log.push(['구독 지움']);
        if (this.unsubscribeFails) throw new Error('못 지움');
        this.subscribed = false;
        return true;
      },
    };
  }

  registration(): object | null {
    this.log.push(['서비스 워커 찾음']);
    if (!this.worker) return null;
    return { pushManager: {
      getSubscription: async () => (this.subscribed ? this.subscription() : null),
      subscribe: async ({ userVisibleOnly, applicationServerKey }: { userVisibleOnly: boolean; applicationServerKey: Uint8Array }) => {
        this.log.push(['구독함', userVisibleOnly, [...applicationServerKey]]);
        this.subscribed = true;
        return this.subscription();
      },
    } };
  }

  ask(): Promise<string> {
    this.log.push(['허락 물음']);
    if (this.asked instanceof Error) return Promise.reject(this.asked);
    this.permission = this.asked;
    return Promise.resolve(this.asked);
  }

  note(word: string): void {
    this.log.push([word, document.body.innerHTML]);
  }

  async settle(word: string): Promise<void> {
    for (let i = 0; i < 6; i += 1) await nextTurn();
    this.note(word);
  }

  async click(selector: string): Promise<void> {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    document.querySelector(selector)!.dispatchEvent(event);
    this.note(`${selector} 누른 바로 뒤 · 막음 ${event.defaultPrevented}`);
    await this.settle(`${selector} 누름`);
  }

  async comeBack(visible = 'visible'): Promise<void> {
    this.visible = visible;
    document.dispatchEvent(new Event('visibilitychange'));
    await this.settle(`화면 ${visible}`);
  }
}

export const ok = (data: unknown): Answer => () => new Response(JSON.stringify({ success: true, data }));
export const answer = (body: unknown, status = 200): Answer => () => new Response(JSON.stringify(body), { status });
export const cut: Answer = () => { throw new TypeError('Failed to fetch'); };
export const publicKey = ok({ public_key: 'AQID-_8' });

const run = (text: string): void => { new Function(text.replace(/\r\n/g, '\n'))(); };

export const pushPair = {
  old: () => run(pushText),
  now: () => import('../../../frontend/alerts/push_main'),
};
export const syncPair = {
  old: () => {
    Object.defineProperty(document, 'currentScript', { value: document.querySelector('script[data-alert-sync-target]'), configurable: true });
    run(syncText);
    delete (document as unknown as Page).currentScript;
  },
  now: () => import('../../../frontend/alerts/sync_main'),
};
type Pair = { old: () => unknown; now: () => unknown };

let undo: (() => void)[] = [];

function put(target: object, name: string, get: () => unknown): void {
  Object.defineProperty(target, name, { get, configurable: true });
  undo.push(() => { delete (target as Page)[name]; });
}

function trackListeners(): void {
  const original = document.addEventListener;
  document.addEventListener = ((type: string, listener: EventListener, options?: boolean) => {
    original.call(document, type, listener, options);
    undo.push(() => document.removeEventListener(type, listener, options));
  }) as typeof document.addEventListener;
  undo.push(() => { document.addEventListener = original; });
}

export function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  NAMES.forEach((name) => { delete page[name]; });
  window.sessionStorage.clear();
  document.body.innerHTML = '';
}

function prepareDevice(player: Player): void {
  put(navigator, 'userAgent', () => player.ua);
  put(navigator, 'platform', () => player.platform);
  put(navigator, 'maxTouchPoints', () => player.touch);
  put(document, 'readyState', () => player.readyState);
  put(document, 'visibilityState', () => player.visible);
  vi.spyOn(window, 'matchMedia').mockImplementation(() => ({ matches: player.standalone }) as MediaQueryList);
  if (!player.supported) return;
  put(navigator, 'serviceWorker', () => ({}));
  page.PushManager = class {};
  page.Notification = { get permission() { return player.permission; }, requestPermission: () => player.ask() };
}

function preparePage(player: Player): void {
  const { log } = player;
  vi.setSystemTime(new Date('2026-12-16T14:00:00+09:00'));
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => player.fetch(url, init));
  page.FOMSNotificationWrite = { fetch: (url: string, init: RequestInit) => { log.push(['쓰기 도우미']); return player.fetch(url, init); } };
  page.FOMSNotificationBadge = {
    refresh: (options: unknown) => { log.push(['배지 다시 물음', options]); },
    subscribe: (name: string, listener: (count: unknown) => void) => { log.push(['배지 구독', name]); page.tellBadge = listener; },
  };
  page.fomsRegisterServiceWorker = async () => player.registration();
  page.fomsShowToast = (...words: unknown[]) => { log.push(['띠 글', ...words]); };
  page.FOMSDrawingAlert = {
    handle: (item: unknown) => { log.push(['확인창', item]); if (item === '깨진 것') throw new Error('깨짐'); },
    dismiss: (id: unknown) => { log.push(['창 닫음', id]); },
  };
  page.BroadcastChannel = function make(name: string) {
    log.push(['통로 엶', name]);
    player.channel = { postMessage: (data: unknown) => { log.push(['다른 탭에 알림', data]); } } as Player['channel'];
    return player.channel;
  };
  for (const name of ['warn', 'error'] as const) {
    vi.spyOn(console, name).mockImplementation((...words) => { log.push([`${name} 기록`, ...words.map(String)]); });
  }
}

export async function play(script: Script, load: () => unknown, before?: Before): Promise<Player> {
  clear();
  vi.resetModules();
  const player = new Player();
  document.body.innerHTML = `<button data-foms-notif-open id="bell"><i>종</i></button><p id="elsewhere">다른 곳</p>${plainHtml(panelTemplate)}`;
  trackListeners();
  preparePage(player);
  before?.(player);
  prepareDevice(player);
  if (player.target !== null) {
    const tag = document.createElement('script');
    tag.type = 'text/plain';
    tag.setAttribute('data-alert-sync-target', player.target);
    document.body.appendChild(tag);
  }
  await load();
  await player.settle('실은 뒤');
  await script(player);
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것을 돌려준다. */
export async function same(pair: Pair, script: Script, before?: Before): Promise<Player> {
  vi.useFakeTimers({ toFake: ['Date'] });
  onTestFinished(() => { clear(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
  const old = await play(script, pair.old, before);
  const now = await play(script, pair.now, before);
  expect(now.log).toEqual(old.log);
  return now;
}

/** 적힌 것 가운데 그 낱말로 시작하는 것만. */
export function noted(player: Player, word: string): unknown[][] {
  return (player.log as unknown[][]).filter((line) => line[0] === word);
}

export const words = (player: Player): unknown[] => player.log.map((line) => (line as unknown[])[0]);
