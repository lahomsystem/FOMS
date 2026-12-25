import { describe, expect, test, vi } from 'vitest';
import type { Server } from '../../support/server';
import { cut, delayed, page } from '../../support/server';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { openSheet, play, screenWith, swap } from './bar-scenes';
import { tap } from './scenes';

useHandClock();

const LOG_ROUTE = 'GET /erp/as/timeline/7';
const RETRY = '.foms-ship-sheet__btn--wide';
const TIME = 'input[data-tablet-assign-time]';

const file = (id: string, more: string): string => `<button type="button" id="${id}" class="as-rchart-file" ${more}><i id="${id}-icon"></i>파일</button>`;
const LOG = `<div class="as-rchart"><p>방문함</p>
  <span class="as-rchart-field--billing">유상 10,000원</span><span class="as-billing-state">받을 돈 5,000원</span>
  ${file('photo', 'data-file-url="/files/1" data-file-image="1" data-file-name="문짝.jpg"')}
  ${file('no-name', 'data-file-url="/files/2" data-file-image="1"')}
  ${file('paper', 'data-file-url="/files/3" data-file-image="0" data-file-name="견적.pdf"')}
  ${file('no-url', '')}</div>`;

const logBox = (id = 7): string => `<div class="foms-ship-sheet__aslog" data-ship-as-log-url="/erp/as/timeline/${id}?readonly=1"><p>처음 글</p></div>`;
const sheet = (inside: string): string => `<div class="foms-ship-sheet" data-order-id="7">${inside}</div>`;
const TIMES = `<input type="text" data-tablet-assign-time value="오후 3시">
  <button type="button" id="morning" data-tablet-time-chip value="오전 8시">8시</button>
  <button type="button" id="no-value" data-tablet-time-chip> 오후 1시 </button>
  <button type="button" id="custom" data-tablet-time-custom-trigger>직접</button>`;

const markup = (text: string, status = 200) => () => new Response(text, { status, headers: { 'Content-Type': 'text/html' } });
const answer = (text: string) => (server: Server): void => server.on(LOG_ROUTE, () => markup(text));

const box = (watch: Watch): HTMLElement => watch.find('[data-ship-as-log-url]');
const noteBox = (watch: Watch): void => watch.note('기록', box(watch).getAttribute('data-ship-as-log-state'), box(watch).textContent.replace(/\s+/g, ' ').trim());
const boxes = (calls: unknown[][]): unknown[][] => calls.filter(([name]) => name === '기록').map(([, ...seen]) => seen);

describe('고른 날짜 붙이기', () => {
  /** 서랍을 여는 공용 스크립트가 누름을 받을 때 본 주소. */
  async function urlAt(selector: string, day?: string): Promise<unknown> {
    const { calls } = await play(async (watch) => {
      watch.find(selector).addEventListener('click', () => watch.note('주소', watch.find(selector).getAttribute('data-foms-sheet-url')));
      await watch.press(`${selector} td`);
    }, { markup: screenWith(undefined, day) });
    return calls.find(([name]) => name === '주소')?.[1];
  }

  test('줄을 누르면 서랍이 열리기 전에 고른 날짜가 붙고, 앞서 붙은 것은 떨어진다', async () => {
    expect(await urlAt('#row')).toBe('/erp/shipment/sheet/1?date=2026-12-16');
  });

  test.each(['', '2026-12-1', '2026-12-160', '오늘'])('날짜가 "%s" 이면 붙이지 않는다', async (day) => {
    expect(await urlAt('#row', day)).toBe('/erp/shipment/sheet/1');
  });

  test('주소가 빈 줄과 출고표 밖의 줄은 그대로 둔다', async () => {
    expect(await urlAt('#no-url')).toBe('');
    expect(await urlAt('#other-row')).toBe('/erp/other/1?old=1');
  });

  test('날짜를 적은 자리가 없으면 붙이지 않는다', async () => {
    const { html } = await play(async (watch) => {
      watch.find('#shipment-dashboard-config').remove();
      await tap(watch, '#cell');
    });
    expect(html).toContain('data-foms-sheet-url="/erp/shipment/sheet/1"');
  });
});

describe('시간 단추', () => {
  test.each([['#morning', '오전 8시', false], ['#no-value', '오후 1시', false], ['#custom', '', true]])('%s 를 누르면 시간 칸이 "%s"', async (selector, value, focused) => {
    const { calls } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet(TIMES)));
      await tap(watch, selector);
      watch.note('시간', watch.find<HTMLInputElement>(TIME).value, document.activeElement === watch.find(TIME));
    });
    expect(calls).toContainEqual(['시간', value, focused]);
  });

  test('시간 칸이 없거나 서랍 밖의 단추면 아무 일도 없다', async () => {
    const { calls } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet('<button id="lonely" data-tablet-time-chip value="오전 8시">8시</button>')));
      await tap(watch, '#lonely');
      await watch.step(() => openSheet(TIMES));
      await tap(watch, '#morning');
      watch.note('시간', watch.find<HTMLInputElement>(TIME).value);
    });
    expect(calls).toContainEqual(['시간', '오후 3시']);
  });
});

describe('AS 기록', () => {
  test('서랍이 들어오면 기록을 받아 붙이고 금액 칸은 지운다', async () => {
    const { calls, html, requests } = await play(async (watch) => {
      const late = watch.step(() => openSheet(sheet(logBox())));
      watch.note('기록', box(watch).getAttribute('data-ship-as-log-state'), box(watch).textContent);
      await late;
      noteBox(watch);
    }, { answers: answer(LOG) });
    expect(boxes(calls)).toEqual([['loading', 'AS 기록을 불러오는 중이에요…'], ['done', '방문함 파일 파일 파일 파일']]);
    expect(html).not.toMatch(/원<|billing/);
    expect(requests).toEqual([{ method: 'GET', path: '/erp/as/timeline/7', query: { readonly: '1' }, body: null }]);
    expect(calls).toContainEqual(['fetch', '/erp/as/timeline/7?readonly=1', undefined, 'same-origin', false, { 'X-Requested-With': 'foms-ship-sheet' }, undefined]);
  });

  test.each(['', '<p>기록 없음</p>'])('받은 글(%s)에 기록이 없으면 없다고 적는다', async (text) => {
    const { calls } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet(logBox())));
      noteBox(watch);
    }, { answers: answer(text) });
    expect(boxes(calls)).toEqual([['done', 'AS 기록이 없어요']]);
  });

  test.each([
    ['500', () => page(500)], ['404', () => page(404)], ['409', () => page(409)], ['끊김', () => cut],
  ])('%s 이면 못 불러왔다고 적고, 다시 불러오기로 받는다', async (_, reply) => {
    const { calls, requests } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet(logBox())));
      noteBox(watch);
      await tap(watch, RETRY);
      noteBox(watch);
    }, { answers: (server) => server.on(LOG_ROUTE, () => (server.requests.length > 1 ? markup(LOG) : reply())) });
    expect(boxes(calls)).toEqual([['error', 'AS 기록을 못 불러왔어요다시 불러오기'], ['done', '방문함 파일 파일 파일 파일']]);
    expect(requests).toHaveLength(2);
  });

  test('다시 불러오기를 잇달아 두 번 누르면 두 번 부른다', async () => {
    const { requests } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet(logBox())));
      const again = watch.find(RETRY);
      await watch.step(() => { again.click(); again.click(); });
      noteBox(watch);
    }, { answers: (server) => server.on(LOG_ROUTE, () => page(500)) });
    expect(requests).toHaveLength(3);
  });

  test.each([['기록', markup(LOG)], ['오류', page(500)]])('늦은 %s 답이 오기 전에 다른 서랍으로 바뀌면 버린다', async (_, late) => {
    const waits: ReturnType<typeof delayed>[] = [];
    const { calls, html } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet(logBox())));
      const old = box(watch);
      await watch.step(() => openSheet(sheet('<p>다른 줄</p>')));
      await watch.step(() => waits[waits.length - 1]?.send(late));
      watch.note('기록', old.getAttribute('data-ship-as-log-state'), old.textContent);
    }, { answers: (server) => {
      const wait = delayed();
      waits.push(wait);
      server.on(LOG_ROUTE, () => wait.reply);
    } });
    expect(waits).toHaveLength(2);
    expect(boxes(calls)).toEqual([['loading', 'AS 기록을 불러오는 중이에요…']]);
    expect(html).toContain('다른 줄');
  });

  test('다른 곳에 들어온 조각이거나 AS 기록 자리가 없으면 부르지 않는다', async () => {
    const { requests } = await play(async (watch) => {
      await watch.step(() => openSheet(sheet(logBox()), 'erp-shell'));
      await watch.step(() => openSheet(sheet('<p>AS 아님</p>')));
      await watch.step(() => openSheet(sheet('<div data-ship-as-log-url=""></div>')));
      await watch.step(() => openSheet(sheet(logBox().replace('<div', '<div data-ship-as-log-state="done"'))));
    });
    expect(requests).toEqual([]);
  });
});

describe('AS 기록의 파일', () => {
  /** 기록을 받아 두고 파일을 누른다. */
  async function pressFile(selector: string, prepare: (watch: Watch) => void = () => undefined): Promise<unknown[][]> {
    const { calls } = await play(async (watch) => {
      prepare(watch);
      await watch.step(() => openSheet(sheet(TIMES + logBox())));
      await tap(watch, selector);
    }, { answers: answer(LOG) });
    return calls.filter(([name]) => name === 'open' || name === '사진');
  }
  const withViewer = (watch: Watch): void => {
    vi.stubGlobal('GlobalImageViewer', { open: (...call: unknown[]) => watch.note('사진', ...call) });
  };

  test('사진은 사진 창으로 열고, 이름이 없으면 비워 둔다', async () => {
    expect(await pressFile('#photo-icon', withViewer)).toEqual([['사진', [{ url: '/files/1', name: '문짝.jpg', type: 'image' }], 0]]);
    expect(await pressFile('#no-name', withViewer)).toEqual([['사진', [{ url: '/files/2', name: '', type: 'image' }], 0]]);
  });

  test('사진 창이 없거나 사진이 아니면 새 탭으로 연다', async () => {
    expect(await pressFile('#paper', withViewer)).toEqual([['open', '/files/3', '_blank', 'noopener']]);
    vi.unstubAllGlobals();
    expect(await pressFile('#photo')).toEqual([['open', '/files/1', '_blank', 'noopener']]);
  });

  test('주소가 없거나 AS 화면의 스크립트가 남아 있으면 열지 않는다', async () => {
    expect(await pressFile('#no-url')).toEqual([]);
    expect(await pressFile('#photo', () => { vi.stubGlobal('__FOMS_AS_TIMELINE_BOUND', true); })).toEqual([]);
  });
});

test('화면을 다시 받아도 기록을 한 번만 부른다', async () => {
  const { requests } = await play(async (watch) => {
    await watch.step(() => swap(screenWith()));
    await watch.step(() => openSheet(sheet(logBox())));
  }, { answers: answer(LOG) });
  expect(requests).toHaveLength(1);
});

test('서랍을 연 채 다른 탭으로 가도 남은 서랍의 시간 단추가 눌린다', async () => {
  const { calls } = await play(async (watch) => {
    await watch.step(() => openSheet(sheet(TIMES)));
    await watch.step(() => swap(null));
    await watch.press('#morning');
    watch.note('시간', watch.find<HTMLInputElement>(TIME).value);
  });
  expect(calls).toContainEqual(['시간', '오전 8시']);
});
