/** 스크립트를 돌릴 브라우저 흉내. 시계 · 요청 · 알림 · 주소 이동을 붙잡아 일어난 일을 차례대로 적는다. */
import { vi } from 'vitest';
import sharedWriter from '../../../static/js/foms/foms-write.js?raw';

/** [상태 번호, 본문]. 본문이 글이면 JSON 이 아닌 답이고, 'cut' 은 인터넷이 끊긴 것이다. */
export type Answer = [status: number, body: unknown] | 'cut';
export type Log = unknown[][];

export interface Browser {
  /** 차례대로 주는 답. */
  answers: Answer[];
  /** 공용 저장 함수(`fomsMutationFetch` · `fomsWriteFetch`)가 실리지 않은 화면. */
  noWriter?: boolean;
  /** 확인 창에 [취소]를 누른다. */
  sayNo?: boolean;
  /** 브라우저 기억에 미리 들어 있는 것. */
  session?: Record<string, string>;
  local?: Record<string, string>;
  /** 주소. 비우면 생산 첫 화면이다. */
  url?: string;
}

const NOW = new Date('2026-12-16T14:00:00+09:00');

/** 기록에 넣을 수 있는 꼴로 바꾼다. 화면 요소는 여는 태그만 남긴다. */
export function plain(value: unknown, depth = 0): unknown {
  if (value instanceof Element) return value.outerHTML.replace(/ data-started[\w-]*=""/g, '').slice(0, 120);
  if (typeof value === 'function') return 'function';
  if (value instanceof FormData) return Array.from(value.entries(), ([name, item]) => [name, item instanceof File ? item.name : item]);
  if (value instanceof File) return ['file', value.name, value.size];
  if (value instanceof Headers) return Object.fromEntries(value.entries());
  if (value instanceof AbortSignal) return 'signal';
  if (Array.isArray(value)) return value.map((item) => plain(item, depth + 1));
  if (value && typeof value === 'object') {
    if (depth > 6) return 'deep';
    return Object.fromEntries(Object.entries(value).map(([name, item]) => [name, plain(item, depth + 1)]));
  }
  return value;
}

function stubNetwork(browser: Browser, log: Log): void {
  const reply = async (via: string, url: unknown, init: unknown): Promise<Response> => {
    log.push([via, String(url), plain(init)]);
    const answer = browser.answers.shift();
    if (!answer) throw new TypeError('남은 답이 없습니다');
    if (answer === 'cut') throw new TypeError('Failed to fetch');
    const [status, body] = answer;
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status });
  };
  vi.stubGlobal('fetch', (url: unknown, init: unknown) => reply('fetch', url, init));
  if (browser.noWriter) return;
  // 공용 저장 함수는 답을 정리해서 돌려준다. 흉내 내지 않고 실제 것을 돌린다.
  vi.stubGlobal('fomsMutationFetch', undefined);
  vi.stubGlobal('fomsWriteFetch', undefined);
  new Function(sharedWriter)();
}

function stubAddress(url: string, log: Log): void {
  const address = new URL(url, 'https://foms.test');
  const target = {
    reload: () => { log.push(['reload']); },
    assign: (to: unknown) => { log.push(['go', String(to)]); },
    replace: (to: unknown) => { log.push(['replace', String(to)]); },
    toString: () => address.href,
  };
  vi.stubGlobal('location', new Proxy(target, {
    get: (own, name) => Reflect.get(own, name) ?? Reflect.get(address, name),
    set: (_own, name, value) => { log.push(['go', name, String(value)]); return true; },
  }));
  for (const name of ['pushState', 'replaceState'] as const) {
    vi.spyOn(window.history, name).mockImplementation((state, _title, to) => {
      log.push([name, plain(state), to ? String(to) : to]);
      if (to) address.href = new URL(String(to), address.href).href;
    });
  }
  vi.spyOn(window.history, 'back').mockImplementation(() => { log.push(['back']); });
}

function stubChance(): void {
  let turn = 0;
  vi.spyOn(Math, 'random').mockImplementation(() => { turn += 1; return (turn % 97) / 97; });
  vi.spyOn(crypto, 'randomUUID').mockImplementation(() => { turn += 1; return `0000-0000-0000-0000-${turn}`; });
}

export function stubBrowser(browser: Browser, log: Log): void {
  vi.useFakeTimers({ now: NOW, toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'requestAnimationFrame', 'cancelAnimationFrame'] });
  sessionStorage.clear();
  localStorage.clear();
  for (const [name, value] of Object.entries(browser.session ?? {})) sessionStorage.setItem(name, value);
  for (const [name, value] of Object.entries(browser.local ?? {})) localStorage.setItem(name, value);
  stubNetwork(browser, log);
  stubAddress(browser.url ?? '/erp/production/home', log);
  stubChance();
  vi.stubGlobal('confirm', (text: unknown) => { log.push(['confirm', text]); return !browser.sayNo; });
  vi.stubGlobal('alert', (text: unknown) => { log.push(['alert', text]); });
  vi.stubGlobal('fomsShowToast', (...all: unknown[]) => { log.push(['toast', ...all.map((item) => plain(item))]); });
  vi.stubGlobal('scrollTo', (...all: unknown[]) => { log.push(['scrollTo', plain(all)]); });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function scroll(this: Element, how) { log.push(['scrollIntoView', plain(this), plain(how)]); });
}

/** 스크립트가 문서와 창에 단 이벤트를 적어 두었다가, 돌려준 함수를 부르면 모두 뗀다. 화면 요소에 단 것은 화면과 함께 사라진다. */
export function watchEvents(log: Log): () => void {
  const added: [EventTarget, unknown[]][] = [];
  const spies = [document, window].map((target) => {
    const original = target.addEventListener as (...all: unknown[]) => void;
    return vi.spyOn(target, 'addEventListener').mockImplementation((...args: unknown[]) => {
      added.push([target, args]);
      original.apply(target, args);
    });
  });
  const failed = (event: Event): void => { log.push(['error', (event as ErrorEvent).message]); };
  /** 누르기와 자판이 창까지 올라왔는지, 브라우저가 제 할 일을 하게 두었는지. */
  const reached = (event: Event): void => {
    log.push(['reached', event.type, event.defaultPrevented]);
    if ((event.target as Element).closest?.('a')) event.preventDefault();
  };
  window.addEventListener('error', failed);
  window.addEventListener('click', reached);
  window.addEventListener('keydown', reached);
  const send = document.dispatchEvent;
  spies.push(vi.spyOn(document, 'dispatchEvent').mockImplementation((event: Event) => {
    if (event.type.startsWith('foms:') && event.type !== 'foms:offered') log.push(['event', event.type, plain((event as CustomEvent).detail)]);
    return send.call(document, event);
  }) as never);
  return () => {
    window.removeEventListener('error', failed);
    window.removeEventListener('click', reached);
    window.removeEventListener('keydown', reached);
    spies.forEach((spy) => spy.mockRestore());
    added.forEach(([target, args]) => (target.removeEventListener as (...all: unknown[]) => void).apply(target, args));
  };
}

/** 스크립트가 창에 걸어 둔 이름을 모두 걷어 내는 함수를 돌려준다. */
export function watchGlobals(): () => void {
  const before = new Set(Object.getOwnPropertyNames(window));
  return () => {
    for (const name of Object.getOwnPropertyNames(window)) if (!before.has(name)) Reflect.deleteProperty(window, name);
  };
}
