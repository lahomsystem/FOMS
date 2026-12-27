/** 휴대폰 주문 목록의 이어 받기와, 주소가 가리키는 주문 찾아가기. */

import { beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import { cut, startServer, type Reply } from '../../support/server';
import { need, settled, textOf, textsOf } from '../../support/screen';

const PATH = 'GET /erp/dashboard';
const SCROLL = '[data-foms-mobile-queue-scroll]';

/** 목록 끝이 보이는 때를 시험이 정한다. */
class EndWatcher {
  static all: EndWatcher[] = [];
  watching = false;
  constructor(private readonly tell: (entries: { isIntersecting: boolean }[]) => void) {
    EndWatcher.all.push(this);
  }
  observe(): void { this.watching = true; }
  disconnect(): void { this.watching = false; }
  reach(isIntersecting = true): void { if (this.watching) this.tell([{ isIntersecting }]); }
}

beforeEach(() => {
  EndWatcher.all = [];
  vi.stubGlobal('IntersectionObserver', EndWatcher);
  onTestFinished(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
    window.history.replaceState(null, '', '/');
    document.body.innerHTML = '';
  });
});

/** 셸이 화면을 갈아 끼운 것처럼 연다. */
async function show(html: string): Promise<void> {
  document.body.innerHTML = '';
  await import('../../../../frontend/board/queue/start');
  document.body.innerHTML = html;
  EndWatcher.all = [];
  document.dispatchEvent(new Event('foms:main-content-swapped'));
}

function listOf(next: number, total: number): string {
  return `<section data-foms-mobile-queue-scroll data-next-page="${next}" data-total-pages="${total}">
    <div data-foms-mobile-queue-list><article>1쪽</article></div>
    <span data-foms-mobile-queue-page>1 / ${total}</span><div data-foms-mobile-queue-sentinel></div></section>`;
}

function chunkOf(page: number, next: number, total: number): string {
  return `<div data-foms-mobile-queue-chunk data-next-page="${next}" data-total-pages="${total}" data-page-label="${page} / ${total}"><article>${page}쪽</article></div>`;
}

function answer(html: string): Reply {
  return () => () => new Response(html, { headers: { 'Content-Type': 'text/html' } });
}

async function openList(next: number, total: number) {
  window.history.replaceState(null, '', '/erp/dashboard?view=queue');
  const server = startServer();
  await show(listOf(next, total));
  const reach = async (): Promise<void> => { EndWatcher.all[0]!.reach(); await settled(); };
  return { server, reach, root: need(document, SCROLL) };
}

test('끝까지 내리면 다음 쪽을 이어 붙이고, 마지막 쪽 뒤에는 더 받지 않는다', async () => {
  const { server, reach, root } = await openList(2, 3);
  server.on(PATH, (sent) => answer(sent.query.page === '2' ? chunkOf(2, 3, 3) : chunkOf(3, 0, 3))(sent));
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽', '2쪽']);
  expect(textOf(root, '[data-foms-mobile-queue-page]')).toBe('2 / 3');
  expect(root.dataset.nextPage).toBe('3');

  await reach();
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽', '2쪽', '3쪽']);
  expect(server.requests.map(({ query }) => query)).toEqual([
    { view: 'queue', page: '2', mobile_chunk: '1' },
    { view: 'queue', page: '3', mobile_chunk: '1' },
  ]);
  expect(EndWatcher.all[0]!.watching).toBe(false);
});

test('받는 동안 또 끝에 닿아도 한 번만 받고, 끝이 안 보이면 받지 않는다', async () => {
  const { server } = await openList(2, 3);
  server.on(PATH, answer(chunkOf(2, 3, 3)));
  EndWatcher.all[0]!.reach(false);
  expect(server.requests).toEqual([]);
  EndWatcher.all[0]!.reach();
  EndWatcher.all[0]!.reach();
  await settled();
  expect(server.requests).toHaveLength(1);
});

test('목록 전체가 오면 그 목록에 적힌 쪽 번호를 따른다', async () => {
  const { server, reach, root } = await openList(2, 5);
  server.on(PATH, answer(`<section data-foms-mobile-queue-scroll data-next-page="0" data-total-pages="2" data-page-label="2 / 2">${chunkOf(2, 4, 5)}</section>`));
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽', '2쪽']);
  expect([root.dataset.nextPage, root.dataset.totalPages]).toEqual(['0', '2']);
  expect(textOf(root, '[data-foms-mobile-queue-page]')).toBe('2 / 2');
});

test('카드가 없는 답이 오면 한 쪽 넘긴다', async () => {
  const { server, reach, root } = await openList(2, 2);
  server.on(PATH, answer('<p>안내</p>'));
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽']);
  expect(root.dataset.nextPage).toBe('3');
});

test('오류 화면이 와도 한 쪽 넘어가고, 다시 끝에 닿으면 그다음 쪽을 받는다', async () => {
  const { server, reach, root } = await openList(2, 3);
  server.on(PATH, (sent) => (sent.query.page === '2'
    ? () => new Response('<h1>오류</h1>', { status: 500, headers: { 'Content-Type': 'text/html' } })
    : answer(chunkOf(3, 0, 3))(sent)));
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽']);
  expect(root.dataset.nextPage).toBe('3');
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽', '3쪽']);
});

test('받은 카드에 전체 쪽수와 쪽 글이 없으면 알던 대로 둔다', async () => {
  const { server, reach, root } = await openList(2, 3);
  server.on(PATH, answer('<div data-foms-mobile-queue-chunk data-next-page="3"><article>2쪽</article></div>'));
  await reach();
  expect(textsOf(root, 'article')).toEqual(['1쪽', '2쪽']);
  expect([root.dataset.nextPage, root.dataset.totalPages]).toEqual(['3', '3']);
  expect(textOf(root, '[data-foms-mobile-queue-page]')).toBe('1 / 3');
});

test('연결이 끊기면 콘솔에 남기고, 다시 끝에 닿으면 같은 쪽을 받는다', async () => {
  const failed = vi.spyOn(console, 'error').mockImplementation(() => undefined);
  onTestFinished(() => { failed.mockRestore(); });
  const { server, reach } = await openList(2, 3);
  server.on(PATH, () => cut);
  await reach();
  await reach();
  expect(server.requests.map(({ query }) => query.page)).toEqual(['2', '2']);
  expect(failed).toHaveBeenCalledTimes(2);
});

test('다음 쪽이 없으면 지켜보지 않고, 같은 목록은 한 번만 지켜본다', async () => {
  await openList(0, 1);
  expect(EndWatcher.all).toHaveLength(0);
  await openList(2, 3);
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  expect(EndWatcher.all).toHaveLength(1);
});

/** happy-dom 은 자리를 재지 않으므로 숨은 것인지를 시험이 정한다. */
async function openWithFocus(html: string, hidden: string): Promise<{ moved: string[] }> {
  // 앞 시험이 화면을 열며 건 0.32초 기다림이 이 시험 안에서 울리지 않게, 다 끝난 다음 시작한다.
  await new Promise((done) => setTimeout(done, 340));
  vi.useFakeTimers();
  const moved: string[] = [];
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
    configurable: true,
    get(this: HTMLElement) { return this.matches(hidden) ? null : document.body; },
  });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element) { moved.push(this.id); });
  onTestFinished(() => {
    vi.restoreAllMocks();
    Reflect.deleteProperty(HTMLElement.prototype, 'offsetParent');
  });
  window.history.replaceState(null, '', '/erp/dashboard?focus_order=12');
  await show(html);
  await vi.advanceTimersByTimeAsync(400);
  return { moved };
}

const CARD_AND_ROW = `<table><tbody><tr id="row" data-order-id="12"></tr></tbody></table>
  <div id="other" class="foms-queue-card-v2" data-order-id="13"></div><div id="card" class="foms-queue-card-v2" data-order-id="12"></div>`;

test.each([
  ['카드가 보이면 카드로', '#none', 'card'],
  ['카드가 숨었으면 표의 줄로', '#card', 'row'],
  ['둘 다 숨었으면 카드로', '#card, #row', 'card'],
])('%s 옮기고 잠깐 눈에 띄게 한다', async (_name, hidden, expected) => {
  const { moved } = await openWithFocus(CARD_AND_ROW, hidden);
  expect(moved).toEqual([expected]);
  expect(Array.from(document.querySelectorAll('.is-focused.table-info'), ({ id }) => id)).toEqual([expected]);
  await vi.advanceTimersByTimeAsync(2600);
  expect(document.querySelectorAll('.is-focused, .table-info')).toHaveLength(0);
});

test('가리키는 주문이 화면에 없으면 움직이지 않는다', async () => {
  const { moved } = await openWithFocus('<div class="queue-card" data-order-id="99"></div>', '#none');
  expect(moved).toEqual([]);
});
