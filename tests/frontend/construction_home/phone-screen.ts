/** 휴대폰 시공 화면을 옛 스크립트와 새 스크립트로 한 번씩 돌려 견준다. 이름은 모두 지어낸 것이다. */
import { expect, onTestFinished, vi } from 'vitest';
import oldDone from '../../../static/js/construction/foms-as-done.js?raw';
import oldLeft from '../../../static/js/construction/foms-as-left.js?raw';
import oldUndo from '../../../static/js/construction/foms-cons-undo.js?raw';
import oldHome from '../../../static/js/construction/foms-field-home.js?raw';
import { need, settled } from '../support/screen';
import { startServer } from '../support/server';
import type { Reply } from '../support/server';

export const NOW = 1_700_000_000_000;

type Side = 'old' | 'new';
type Listening = Pick<EventTarget, 'addEventListener' | 'removeEventListener'>;

/** 화면이 바깥에 한 일. 차례까지 견준다. */
export type Did = [what: string, ...detail: unknown[]];

export interface Screen {
  root: HTMLElement;
  did: Did[];
  find: <T extends HTMLElement = HTMLElement>(selector: string) => T;
  /** 누르고 답이 다 올 때까지 기다린다. */
  press: (selector: string) => Promise<MouseEvent>;
  write: (selector: string, text: string) => void;
  choose: (selector: string, files: readonly File[]) => void;
  /** 지금 화면의 모양을 적어 둔다. */
  look: (name: string) => void;
  /** 셸이 화면을 새로 갈아 끼운 것처럼 한다. 그사이 스크립트도 처음부터 다시 돈다. */
  comeBack: () => Promise<void>;
  /** 주소로 화면을 처음부터 다시 연 것처럼 한다. */
  openAgain: () => Promise<void>;
}

export interface Setting {
  html: string;
  replies?: Record<string, Reply>;
  /** 확인 창에 하는 대답. */
  agree?: boolean;
  /** 스크립트가 window 에 거는 함수. */
  scripts?: Record<string, (...args: never[]) => unknown>;
  before?: (root: HTMLElement) => void;
}

const OLD = [oldHome, oldDone, oldLeft, oldUndo].map((text) => text.replace(/\r\n/g, '\n'));
const OLD_NAMES = ['__FOMS_FLD_HOME_BOUND', '__FOMS_AS_DONE_BOUND', '__FOMS_AS_LEFT_BOUND', '__FOMS_CONS_UNDO_BOUND', 'FomsFieldHome', 'fomsAsDone', 'fomsHub'];

/** 옛 스크립트는 단 듣기를 떼지 않으므로 무엇을 달았는지 적어 두었다가 대신 뗀다. */
function rememberListeners(): () => void {
  const undo = [document, window].map((target: Listening) => {
    const spy = vi.spyOn(target, 'addEventListener');
    return () => {
      const calls = spy.mock.calls.slice();
      spy.mockClear();
      for (const [name, listener, options] of calls) target.removeEventListener(name, listener, options);
    };
  });
  return () => { for (const each of undo) each(); };
}

function clearNames(): void {
  for (const name of OLD_NAMES) Reflect.deleteProperty(window, name);
}

async function start(side: Side): Promise<void> {
  if (side === 'old') {
    for (const script of OLD) new Function(script)();
  } else {
    vi.resetModules();
    await import('../../../frontend/construction_home/main');
  }
  await settled();
}

function attach(html: string, before?: (root: HTMLElement) => void): HTMLElement {
  const root = document.createElement('div');
  root.className = 'erp-construction-dashboard';
  root.innerHTML = html;
  document.body.append(root);
  before?.(root);
  return root;
}

/** 머리글 차례는 뜻이 없어 이름만 맞춘다. 본문은 글자 그대로 견준다. */
function recordOutside(did: Did[], { replies = {}, agree = true, scripts = {} }: Setting): void {
  const server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const answer = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    did.push(['fetch', init.method, url, init.credentials, init.headers, init.body]);
    return answer(url, init);
  });
  vi.stubGlobal('alert', (text: unknown) => { did.push(['alert', text]); });
  vi.stubGlobal('confirm', (text: string) => { did.push(['confirm', text]); return agree; });
  for (const [name, script] of Object.entries(scripts)) vi.stubGlobal(name, script);
  vi.spyOn(window.location, 'reload').mockImplementation(() => { did.push(['reload']); });
  vi.spyOn(window.location, 'replace').mockImplementation((url) => { did.push(['replace', String(url)]); });
  vi.spyOn(window.location, 'assign').mockImplementation((url) => { did.push(['assign', String(url)]); });
  vi.spyOn(Date, 'now').mockReturnValue(NOW);
  let made = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${made += 1}`);
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { did.push(['revoke', url]); });
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
}

function controls(side: Side, setting: Setting, did: Did[], forget: () => void): Screen {
  const screen: Screen = {
    root: attach(setting.html, setting.before),
    did,
    find: (selector) => need(screen.root, selector),
    press: async (selector) => {
      const event = new MouseEvent('click', { bubbles: true, cancelable: true });
      screen.find(selector).dispatchEvent(event);
      await settled();
      return event;
    },
    write: (selector, text) => {
      const box = screen.find<HTMLTextAreaElement>(selector);
      box.value = text;
      box.dispatchEvent(new Event('input', { bubbles: true }));
    },
    choose: (selector, files) => {
      const input = screen.find(selector);
      Object.defineProperty(input, 'files', { configurable: true, value: files });
      input.dispatchEvent(new Event('change', { bubbles: true }));
    },
    look: (name) => {
      const state = Array.from(screen.root.querySelectorAll<HTMLInputElement>('button, input, textarea'), (box) => [box.disabled, box.readOnly, box.hidden]);
      const copy = screen.root.cloneNode(true) as HTMLElement;
      did.push(['look', name, copy.innerHTML.replace(/\s+/g, ' ').replace(/> | </g, (gap) => gap.trim()), state, (document.activeElement?.cloneNode() as Element | undefined)?.outerHTML.replace(/ data-started="true"/, '')]);
    },
    comeBack: async () => {
      screen.root.remove();
      screen.root = attach(setting.html, setting.before);
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await start(side);
    },
    openAgain: async () => {
      screen.root.remove();
      forget();
      clearNames();
      screen.root = attach(setting.html, setting.before);
      await start(side);
    },
  };
  return screen;
}

async function runOne(side: Side, setting: Setting, play: (screen: Screen) => Promise<void> | void): Promise<Screen> {
  const did: Did[] = [];
  window.sessionStorage.clear();
  window.history.replaceState(null, '', '/erp/construction/dashboard?focus_order=7');
  recordOutside(did, setting);
  const forget = rememberListeners();
  const screen = controls(side, setting, did, forget);
  const close = (): void => {
    screen.root.remove();
    forget();
    clearNames();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  };
  onTestFinished(close);
  await start(side);
  await play(screen);
  await settled();
  screen.look('끝');
  close();
  return screen;
}

/** 같은 화면에서 같은 일을 시켜 화면 모양과 바깥에 한 일이 옛것과 똑같은지 본다. 새 스크립트가 한 일을 돌려준다. */
export async function same(setting: Setting, play: (screen: Screen) => Promise<void> | void): Promise<Did[]> {
  const before = await runOne('old', setting, play);
  const after = await runOne('new', setting, play);
  expect(after.did).toEqual(before.did);
  return after.did;
}

/** 한 일 가운데 그 이름만 고른다. */
export function only(did: readonly Did[], what: string): unknown[][] {
  return did.filter(([name]) => name === what).map(([, ...detail]) => detail);
}

export const bodies = (did: readonly Did[]): unknown[] => only(did, 'fetch').map((call) => (typeof call[4] === 'string' ? JSON.parse(call[4]) : null));
