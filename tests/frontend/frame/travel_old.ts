/** 옛 셸과 새 셸로 똑같이 화면을 옮겨 다니며, 요청 · 기록 · 본문 · 스크롤이 같은 차례로 바뀌는지 견준다. */
import { vi } from 'vitest';
import oldText from '../../../static/js/runtime/erp-shell.js?raw';
import { page, put, same, type Note, type Page, type Pair } from './head_old_and_new';

/** 옛 파일이 숨겨 둔 것을 새 코드와 같은 이름으로 꺼낸다. */
const OPEN = `window.__old = { navigateByShell, prefetchShellFragment, scheduleIdlePrimaryPrefetch, cachePut,
  cacheRow: (key) => fragmentHtmlCache[key], inflightFetch: (key) => inflightFetches[key],
  traffic: { get pendingNav() { return pendingNav; }, get lastSwapDoneAt() { return lastSwapDoneAt; },
    get lastUserNavTs() { return lastUserNavTs; }, get backgroundControllers() { return backgroundControllers; } } };`;

interface Reply {
  status?: number;
  html?: string;
  etag?: string;
  /** 서버가 알려 주는 마지막 주소. */
  canonical?: string;
  /** 다른 곳으로 돌려보냈을 때 브라우저가 적어 주는 주소. */
  url?: string;
  release?: string;
  /** 조각이 아닌 문서를 통째로 보낸다. */
  whole?: boolean;
}

/** 아직 답하지 않은 요청. */
interface Waiting {
  path: string;
  reply: (answer?: Reply) => Promise<void>;
  fail: () => Promise<void>;
}

export interface Trip {
  shell: Page;
  note: Note;
  requests: Waiting[];
  /** 그 주소로 가장 나중에 간 요청. */
  to: (path: string) => Waiting;
  /** 지금 주소 · 본문 · 로딩 표시를 적는다. */
  look: (what: string) => void;
}

/** 시험이 정하는 지금 스크롤 자리. */
export const scroll = { y: 0 };
let shell: Page = {};
let requests: Waiting[] = [];

/** 10초를 넘기면 옛 셸이 첫 화면을 미리 받기 시작하므로, 오래 지난 일은 `later` 로 시계만 돌린다. */
export const settle = (ms = 0): Promise<unknown> => vi.advanceTimersByTimeAsync(ms);
export const later = (ms: number): void => { vi.setSystemTime(Date.now() + ms); };

function takeOld(): void {
  const text = oldText.replace(/\r\n/g, '\n');
  const end = text.lastIndexOf('})();');
  new Function(text.slice(0, end) + OPEN + text.slice(end))();
  shell = page.__old;
}

async function takeNew(): Promise<void> {
  const { bindAnchors } = await import('../../../frontend/frame/shell/anchors');
  shell = Object.assign({}, await import('../../../frontend/frame/shell/navigate'), await import('../../../frontend/frame/shell/prefetch'),
    await import('../../../frontend/frame/shell/fetch'), await import('../../../frontend/frame/shell/cache'),
    await import('../../../frontend/frame/shell/swap'), await import('../../../frontend/frame/shell/traffic'));
  bindAnchors();
}

function response(address: string, { status = 200, html = '', etag, canonical, url = address, release, whole }: Reply): unknown {
  const headers = new Headers();
  if (!whole && status === 200) headers.set('X-FOMS-ERP-FRAGMENT', '1');
  if (etag) headers.set('ETag', etag);
  if (canonical) headers.set('X-FOMS-Canonical-URL', canonical);
  if (release) headers.set('X-Foms-Release', release);
  return { status, ok: status >= 200 && status < 300, url, headers, text: () => Promise.resolve(html) };
}

/** 요청을 적어 두고 시험이 답할 때까지 기다린다. */
function fakeServer(note: Note): void {
  requests = [];
  page.fetch = (address: string, init: RequestInit) => new Promise((resolve, reject) => {
    const path = address.replace(window.location.origin, '');
    note('요청', path, init.credentials, init.headers, init.signal ? '끊을 수 있음' : '끊을 수 없음', Object.keys(init).sort());
    let answered = false;
    init.signal?.addEventListener('abort', () => {
      if (answered) return;
      note('끊김', path);
      reject(new DOMException('aborted', 'AbortError'));
    });
    requests.push({
      path,
      reply: async (answer = {}) => { answered = true; resolve(response(address, answer)); await settle(); },
      fail: async () => { answered = true; reject(new TypeError('network')); await settle(); },
    });
  });
}

/** 문서를 새로 여는 것은 적기만 하고 정말 열지는 않는다. */
function watchPage(note: Note): void {
  const real = window.location;
  const watched = new Proxy(real, {
    get: (_, name) => (name === 'reload' ? () => note('새로 읽음') : Reflect.get(real, name)),
    set: (_, name, value) => { note('문서 열기', name, value); return true; },
  });
  put(window, 'location', () => watched);
  put(window, 'scrollY', () => scroll.y);
  put(window, 'scrollTo', () => (x: number, y: number) => note('스크롤', x, y, document.getElementById('main-content')?.textContent));
  for (const name of ['pushState', 'replaceState'] as const) {
    const change = window.history[name].bind(window.history);
    put(window.history, name, () => (state: unknown, title: string, url: string) => { note(name, state, title, url); change(state, title, url); });
  }
  for (const name of ['foms:main-content-swapped', 'foms:shell-fragment-checked']) {
    document.addEventListener(name, (event) => note(name, (event as CustomEvent).detail, window.location.href));
  }
}

const pair: Pair = {
  old: takeOld,
  now: takeNew,
  names: ['__old', 'FOMS_ERP_SHELL', 'FOMS_RELEASE_WATCH', 'FOMS_LOST_MODULE', 'fetch', 'requestIdleCallback'],
  prepare: (note) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date', 'performance', 'requestAnimationFrame'], now: new Date('2026-12-01T00:00:00Z') });
    Object.assign((window as unknown as { happyDOM: { settings: object } }).happyDOM.settings,
      { disableJavaScriptFileLoading: true, disableCSSFileLoading: true, handleDisabledFileLoadingAsSuccess: true });
    // 읽는 중인 문서에서는 옛 셸이 스스로 미리 받지 않아, 시험이 시킨 일만 남는다.
    put(document, 'readyState', () => 'loading');
    put(window, 'setInterval', () => () => 0);
    sessionStorage.clear();
    scroll.y = 0;
    window.history.replaceState(null, '', '/erp/as');
    document.body.innerHTML = '<nav id="menu"></nav><main id="main-content">처음</main>';
    fakeServer(note);
    watchPage(note);
  },
};

/** `before` 는 셸을 싣기 전에 문서를 차린다. 새것이 적은 것을 돌려준다. */
export function sameTrip(scene: (trip: Trip) => Promise<void> | void, before?: () => void): Promise<unknown[][]> {
  return same(pair, ({ note }) => scene({
    shell,
    note,
    requests,
    to: (path) => requests.filter((request) => request.path.replace(/[?&]foms_shell=fragment|#.*/g, '') === path).pop()!,
    look: (what) => {
      const main = document.getElementById('main-content');
      note(what, window.location.href, main?.innerHTML, main?.getAttribute('aria-busy'),
        document.getElementById('foms-erp-shell-loading-overlay')?.className, shell.traffic.pendingNav?.key ?? null,
        shell.traffic.lastSwapDoneAt, shell.traffic.lastUserNavTs, Object.keys(shell.traffic.backgroundControllers));
    },
  }), before);
}

export const count = (log: unknown[][], what: string): number => log.filter(([name]) => name === what).length;

/** 누른 때를 정한 이벤트를 보낸다. 브라우저가 스스로 할 일이 막혔는지 돌려준다. */
export function press(target: EventTarget, type: string, init: MouseEventInit = {}, timeStamp = performance.now()): boolean {
  const event = new MouseEvent(type, { bubbles: true, cancelable: true, ...init });
  Object.defineProperty(event, 'timeStamp', { value: timeStamp });
  target.dispatchEvent(event);
  return event.defaultPrevented;
}
