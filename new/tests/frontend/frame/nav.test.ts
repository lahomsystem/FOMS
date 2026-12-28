/** 옛 위 메뉴 스크립트와 새 코드에 같은 누름을 시켜, 한 일이 같은지 본다. */
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import oldText from '../../../static/js/global-nav-runtime.js?raw';
import { nextTurn } from '../support/turn';

const BASE = 'http://localhost';
const MENU = `<nav class="layout-global-nav">
  <a id="home" href="/?view=x&b=2&a=1"><span id="inside">주문</span></a>
  <a id="trash" href="/trash#top">휴지통</a>
  <a id="other" href="/erp/shipment">출고</a>
  <a id="hash" href="#">없음</a>
  <a id="blank" href="/trash" target="_blank">새 창</a>
  <a id="file" href="/trash" download>받기</a>
  <a id="skip" href="/trash" data-gnav-ignore="1">그냥</a>
  <a id="away" href="https://example.com/">바깥</a>
  <button id="bare">단추</button>
</nav>
<div id="layout-nav-loading-status"></div>
<a id="outside" href="/trash">메뉴 밖</a>
<main id="main-content">처음</main>`;
const PIECE = '<title>제목</title><p>받은 화면</p><script type="application/json" id="d" nonce="n">{}</script>';

interface Answer { ok?: boolean; fragment?: boolean; html?: string }

type Log = unknown[][];
type Heard = [string, EventListenerOrEventListenerObject, (boolean | AddEventListenerOptions)?];

let log: Log = [];
let answers: Answer[] = [];
let heard: Heard[] = [];
let place = `${BASE}/start`;

const note = (...words: unknown[]): void => { log.push(words); };

function fakeFetch(url: string, options: RequestInit): Promise<unknown> {
  note('요청', url, options.credentials, options.headers);
  const { ok = true, fragment = true, html = PIECE } = answers.shift() ?? {};
  return Promise.resolve({ ok, status: ok ? 200 : 500, headers: { get: () => (fragment ? '1' : null) }, text: () => Promise.resolve(html) });
}

const fakeLocation = {
  origin: BASE,
  get href() { return place; },
  set href(next: string) { note('통째로 열기', next); },
  reload: () => note('새로 읽기'),
};

const stopClick = (event: Event): void => {
  note('기본 동작 막음', event.defaultPrevented);
  event.preventDefault();
};

beforeEach(() => {
  vi.resetModules();
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  (window as unknown as { happyDOM: { setURL(url: string): void } }).happyDOM.setURL(`${BASE}/start`);
  place = `${BASE}/start`;
  vi.stubGlobal('location', fakeLocation);
  vi.stubGlobal('history', { pushState: (state: unknown, _: string, url: string) => { note('방문 기록', state, url); place = url; } });
  vi.stubGlobal('fetch', fakeFetch);
  vi.stubGlobal('requestAnimationFrame', (done: () => void) => { done(); return 1; });
  vi.stubGlobal('scrollTo', (x: number, y: number) => note('굴리기', x, y));
  vi.stubGlobal('scrollY', 40);
  const add = window.addEventListener.bind(window);
  vi.spyOn(window, 'addEventListener').mockImplementation((...words: Heard) => { heard.push(words); add(...words); });
});

afterEach(() => {
  heard.forEach((words) => window.removeEventListener(...words));
  heard = [];
  document.removeEventListener('click', stopClick);
  document.head.innerHTML = '';
  document.body.innerHTML = '';
  document.body.className = '';
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const startOld = async (): Promise<void> => { new Function(oldText)(); };
const startNew = async (): Promise<void> => { await import('../../../frontend/frame/nav/main'); };

async function settle(): Promise<void> {
  await vi.advanceTimersByTimeAsync(0);
  for (let turn = 0; turn < 4; turn += 1) await nextTurn();
  await vi.advanceTimersByTimeAsync(0);
}

function look(label: string): void {
  const nav = document.querySelector('nav')!;
  note(label, document.body.className, nav.getAttribute('data-nav-loading'), document.getElementById('main-content')!.getAttribute('aria-busy'),
    document.getElementById('layout-nav-loading-status')!.textContent, document.getElementById('main-content')!.innerHTML,
    Array.from(document.querySelectorAll('.is-nav-loading-target'), (a) => `${a.id}:${a.getAttribute('aria-disabled')}`),
    Array.from(document.head.querySelectorAll('link'), (link) => `${link.rel} ${link.getAttribute('href')}`));
}

const at = (id: string): HTMLElement => document.getElementById(id)!;
const click = async (id: string, keys: MouseEventInit = {}): Promise<void> => {
  at(id).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...keys }));
  await settle();
  look(`누름 ${id}`);
};
const over = async (id: string, type = 'mouseover', wait = 180): Promise<void> => {
  at(id).dispatchEvent(new Event(type, { bubbles: true }));
  await vi.advanceTimersByTimeAsync(wait);
  await settle();
  look(`올림 ${id}`);
};
const back = async (state: unknown): Promise<void> => {
  window.dispatchEvent(new PopStateEvent('popstate', { state }));
  await settle();
  look('뒤로');
};

async function play(start: () => Promise<void>, story: () => Promise<void>): Promise<Log> {
  vi.resetModules();
  log = [];
  answers = [];
  place = `${BASE}/start`;
  document.head.innerHTML = '';
  document.body.innerHTML = MENU;
  document.addEventListener('click', stopClick);
  document.body.classList.add('is-nav-loading');
  await start();
  await settle();
  look('처음');
  await story();
  heard.forEach((words) => window.removeEventListener(...words));
  heard = [];
  return log;
}

async function same(story: () => Promise<void>): Promise<Log> {
  const before = await play(startOld, story);
  const after = await play(startNew, story);
  expect(after).toEqual(before);
  return after;
}

const of = (entries: Log, word: string): Log => entries.filter(([first]) => first === word);

test('마우스를 올리거나 초점이 가면 미리 받는다', async () => {
  const entries = await same(async () => {
    for (const id of ['inside', 'trash', 'other', 'hash', 'away', 'bare', 'outside']) await over(id);
    await over('trash', 'focusin');
  });
  expect(of(entries, '요청').map(([, url]) => url)).toEqual([`${BASE}/?view=nav-fragment&b=2&a=1`, `${BASE}/trash?view=nav-fragment#top`]);
});

test('잠깐 스친 메뉴는 받지 않고 마지막에 머문 것만 받는다', async () => {
  const entries = await same(async () => {
    await over('home', 'mouseover', 100);
    await over('trash', 'mouseover', 179);
    await over('trash', 'mouseover', 180);
  });
  expect(of(entries, '요청').map(([, url]) => url)).toEqual([`${BASE}/trash?view=nav-fragment#top`]);
});

test('누르면 주문 목록은 본문만 갈아 끼우고 나머지는 그대로 둔다', async () => {
  for (const keys of [{ button: 1 }, { ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { altKey: true }]) {
    await same(() => click('home', keys));
  }
  for (const id of ['hash', 'blank', 'file', 'skip', 'away', 'bare', 'outside', 'other']) await same(() => click(id));
  const entries = await same(() => click('inside'));
  expect(of(entries, '방문 기록')).toEqual([['방문 기록', { gnav: true, gnavKey: '/?a=1&b=2' }, `${BASE}/?view=x&b=2&a=1`]]);
  expect(of(entries, '기본 동작 막음')).toEqual([['기본 동작 막음', true]]);
});

test('받지 못하거나 조각이 아니면 통째로 연다', async () => {
  for (const answer of [{ ok: false }, { fragment: false }]) {
    const entries = await same(async () => {
      answers = [answer];
      await click('trash');
    });
    expect(of(entries, '통째로 열기')).toEqual([['통째로 열기', `${BASE}/trash#top`]]);
  }
});

test('미리 받은 화면은 다시 받지 않고, 떠났던 자리로 굴린다', async () => {
  const entries = await same(async () => {
    await over('trash');
    await click('trash');
    place = `${BASE}/start`;
    await click('trash');
    await back({ gnav: true, gnavKey: '/start' });
    await back({ gnav: true, gnavKey: '/trash' });
    window.dispatchEvent(new Event('pageshow'));
    look('다시 보임');
  });
  expect(of(entries, '굴리기')).toContainEqual(['굴리기', 0, 40]);
});

test('뒤로 가면 본문을 갈아 끼운 적이 있을 때만 새로 읽는다', async () => {
  const entries = await same(async () => {
    await back(null);
    await click('trash');
    await back({ gnav: true });
  });
  expect(of(entries, '새로 읽기')).toHaveLength(1);
});

test.each([[{}], [{ ok: false }], [{ fragment: false }]])('뒤로 간 화면이 없으면 다시 받고, 못 받으면 새로 읽는다: %o', async (answer) => {
  const entries = await same(async () => {
    answers = [answer];
    await back({ gnav: true, gnavKey: '/trash' });
  });
  expect(of(entries, '새로 읽기')).toHaveLength('ok' in answer || 'fragment' in answer ? 1 : 0);
});

test('내 할 일만 보기 단추는 누를 때 그 함수를 찾아 부른다', async () => {
  document.body.innerHTML = '<button id="mine" data-foms-mine-only><i id="icon"></i></button>';
  await startNew();
  expect(() => at('mine').click()).not.toThrow();
  const toggle = vi.fn();
  vi.stubGlobal('toggleGlobalMineOnly', toggle);
  at('icon').click();
  expect(toggle).toHaveBeenCalledTimes(1);
});
