/** PC 에서 줄을 누르면 옆에 세부 창이 열린다. */
import { expect, it } from 'vitest';
import { cut, delayed } from '../../support/server';
import type { Watch } from '../watched';
import { AS_LOG, DRAWER, SHEET, asked, at, board, key, openRows, row, sheet, sheets, swap, text, useSideSheetScreens } from './scenes';

const play = useSideSheetScreens();
const BODY = `${DRAWER}__body`;
const pressAll = (...selectors: string[]) => async (watch: Watch): Promise<void> => {
  for (const selector of selectors) await watch.press(selector);
};

it('줄을 누르면 그날 세부를 받아 PC 에 맞게 보이고, 같은 줄을 다시 누르면 닫는다', async () => {
  const seen = await play(pressAll('#row-1 .customer', '#row-2 .customer', '#row-2 .customer'));
  expect(openRows(seen)).toEqual(['', 'row-1', 'row-2', '']);
  expect(asked(seen)).toEqual([1, 2].map((id) => `GET /erp/shipment/tablet-sheet/${id}?date=2026-12-16&face=pc`));
  const shown = at(seen, 1);
  expect(shown.querySelector(`${DRAWER}__open`)?.getAttribute('href')).toBe('/edit/1');
  expect(shown.querySelector(`${BODY} a[href^="tel:"]`)).toBeNull();
  expect(shown.querySelector(`${BODY} [data-tablet-assign-memo]`)).toBeNull();
  expect(shown.querySelector(`${BODY} .foms-ship-sheet__text`)?.textContent).toBe('문 앞에 두기');
  expect(at(seen, 3).querySelector(BODY)?.innerHTML).toBe('');
});

it.each([
  ['창의 닫기 단추', '[data-pc-ship-close]'], ['세부의 취소 단추', '[data-tablet-sheet-action="sheet-cancel"]'], ['바깥', '#outside'],
])('%s 를 누르면 닫는다', async (_, selector) => {
  expect(openRows(await play(pressAll('#row-1 .customer', selector)))).toEqual(['', 'row-1', '']);
});

it.each(['#names', '#modal', '#menu', '#no-sheet td', `${DRAWER}__title`, `${BODY} [data-tablet-assign-time]`])('열어 둔 채 %s 을(를) 눌러도 닫지 않는다', async (selector) => {
  expect(openRows(await play(pressAll('#row-1 .customer', selector)))).toEqual(['', 'row-1', 'row-1']);
});

it.each([
  'a', '.own-button', '.own-label', '.shipment-edit-list', '.shipment-site-extra-list', '[data-ship-worker-cell]', '.erp-ship-change', '.col-resize-handle',
])('제 일이 따로 있는 %s 을(를) 누르면 열지 않고, 열린 창도 그대로 둔다', async (selector) => {
  const seen = await play(pressAll(`#row-1 ${selector}`, '#row-2 .customer', `#row-1 ${selector}`));
  expect(openRows(seen)).toEqual(['', '', 'row-2', 'row-2']);
});

it('글자를 골라 둔 채로는 열지 않고, 빈칸만 골랐으면 연다', async () => {
  const markup = `${board()}<p id="blank">   </p>`;
  const choose = (watch: Watch, selector: string) => watch.step(() => { window.getSelection()?.selectAllChildren(watch.find(selector)); });
  const seen = await play(async (watch) => {
    await choose(watch, '#row-2 .customer');
    await watch.press('#row-2 .customer');
    await choose(watch, '#blank');
    await watch.press('#row-2 .customer');
    window.getSelection()?.removeAllRanges();
  }, { markup });
  expect(openRows(seen)).toEqual(['', '', '', '', 'row-2']);
});

it('손가락으로 쓰는 화면에서는 아무 일도 하지 않는다', async () => {
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    await key(watch, 'ArrowDown');
  }, { pc: false });
  expect(openRows(seen)).toEqual(['', '', '']);
  expect(seen.requests).toEqual([]);
});

it.each([
  ['날짜와 표시가 이미 있으면 더 붙이지 않는다', '/erp/shipment/tablet-sheet/1?date=2026-12-01&amp;face=phone', undefined, 'date=2026-12-01&face=phone'],
  ['다른 값이 있으면 뒤에 잇는다', '/erp/shipment/tablet-sheet/1?a=1', undefined, 'a=1&date=2026-12-16&face=pc'],
  ['날짜가 비었으면 표시만 붙인다', '/erp/shipment/tablet-sheet/1', '<div id="shipment-dashboard-config" data-selected-date=""></div>', 'face=pc'],
  ['날짜 설정이 없어도 표시는 붙인다', '/erp/shipment/tablet-sheet/1', '', 'face=pc'],
])('세부 주소에 %s', async (_, url, config, query) => {
  const seen = await play(pressAll('#row-1 .customer'), { markup: board(row(1, { url }), config) });
  expect(asked(seen)).toEqual([`GET /erp/shipment/tablet-sheet/1?${query}`]);
});

it('주문 주소는 첫 칸에서 먼저 찾고, 없으면 줄 어디서든 찾고, 그래도 없으면 숨긴다', async () => {
  const inside = row(2, { first: '번호' }).replace('손님 2', '손님 2 <a href="/edit/22" title="주문 상세">보기</a>');
  const markup = board(row(1) + inside + row(3, { first: '<a href="" title="주문 상세">빈 주소</a>' }));
  const seen = await play(pressAll('#row-1 .customer', '#row-2 .customer', '#row-3 .customer', '#row-1 .customer'), { markup });
  const links = [1, 2, 3, 4].map((step) => at(seen, step).querySelector<HTMLAnchorElement>(`${DRAWER}__open`));
  expect(links.map((link) => [link?.getAttribute('href'), link?.hidden])).toEqual([['/edit/1', false], ['/edit/22', false], [null, true], ['/edit/1', false]]);
});

it.each([['서버 오류', () => text('', 500)], ['끊김', () => cut]])('%s 로 못 받으면 알린다', async (_, fail) => {
  const seen = await play(pressAll('#row-1 .customer'), { answers: (server) => server.on(SHEET(1), fail) });
  expect(at(seen, 1).querySelector(BODY)?.textContent).toBe('세부를 못 불러왔어요다시 시도');
});

// 다시 시도 단추는 누르자마자 창에서 빠져, 그 누름이 문서에 닿을 때는 바깥을 누른 것이 된다.
it('다시 시도를 누르면 한 번 더 묻지만 창은 닫힌다', async () => {
  const seen = await play(pressAll('#row-1 .customer', `${DRAWER}__retry`), { answers: (server) => server.on(SHEET(1), () => text('', 500)) });
  expect(seen.requests).toHaveLength(2);
  expect(openRows(seen)).toEqual(['', 'row-1', '']);
});

it.each([['성공', () => text(sheet(1))], ['실패', () => text('', 500)]])('늦게 온 앞 줄의 %s 답은 버린다', async (_, late) => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    await pressAll('#row-1 .customer', '#row-2 .customer')(watch);
    await watch.step(() => slow.send(late()));
  }, { answers: (server) => { slow = delayed(); sheets(server); server.on(SHEET(1), () => slow.reply); } });
  expect(at(seen, 1).querySelector(BODY)?.textContent).toBe('불러오는 중이에요…');
  expect(at(seen, 3).querySelector('.foms-ship-sheet')?.getAttribute('data-order-id')).toBe('2');
});

it('받는 동안 닫았으면 답이 와도 창을 채우지 않는다', async () => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    await pressAll('#row-1 .customer', '#outside')(watch);
    await watch.step(() => slow.send(text(sheet(1))));
  }, { answers: (server) => { slow = delayed(); server.on(SHEET(1), () => slow.reply); } });
  expect(at(seen, 3).querySelector(BODY)?.innerHTML).toBe('');
});

it.each([
  ['복사하면', () => ({ writeText: () => Promise.resolve() }), '복사됨'],
  ['브라우저가 막으면', () => ({ writeText: () => Promise.reject(new Error('막힘')) }), '복사 실패'],
  ['브라우저가 던지면', () => ({ writeText: () => { throw new Error('막힘'); } }), '복사 실패'],
  ['브라우저에 복사가 없으면', () => undefined, '복사 실패'],
])('전화번호를 %s 단추에 "%s" 라고 적는다', async (_, clipboard, label) => {
  const button = `${BODY} .foms-ship-sheet__link-btn`;
  const seen = await play(async (watch) => {
    const real = clipboard();
    const write = real && { writeText: (phone: string) => { watch.note('copy', phone); return real.writeText(); } };
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: write });
    await pressAll('#row-1 .customer', button)(watch);
    Reflect.deleteProperty(navigator, 'clipboard');
  });
  expect(at(seen, 1).querySelector(button)?.textContent).toBe('복사');
  expect(at(seen, 2).querySelector(button)?.textContent).toBe(label);
  expect(seen.calls.filter(([kind]) => kind === 'copy')).toEqual(clipboard() ? [['copy', '01000000000']] : []);
});

it('빈 현장 메모는 줄표로 보인다', async () => {
  const seen = await play(pressAll('#row-1 .customer'), { answers: (server) => server.on(SHEET(1), () => text(sheet(1, { memo: '  ' }))) });
  expect(at(seen, 1).querySelector(`${BODY} .foms-ship-sheet__text`)?.textContent).toBe('-');
});

const AS_BOX = '<div class="foms-ship-sheet__aslog" data-ship-as-log-url="/erp/as/timeline/1?readonly=1">불러오는 중</div>';
const CHART = '<div class="as-rchart"><p class="as-rchart-field--billing">청구</p><p class="as-billing-state">입금</p><p>방문</p></div>';

it.each([
  ['있으면 청구 칸을 빼고 보인다', () => text(CHART), '<div class="as-rchart"><p>방문</p></div>'],
  ['없으면 없다고 적는다', () => text('<p>빈 글</p>'), '<p class="foms-ship-sheet__muted">AS 기록이 없어요</p>'],
  ['서버 오류면 못 받았다고 적는다', () => text('', 500), '<p class="foms-ship-sheet__muted">AS 기록을 못 불러왔어요</p>'],
  ['끊기면 못 받았다고 적는다', () => cut, '<p class="foms-ship-sheet__muted">AS 기록을 못 불러왔어요</p>'],
])('AS 기록이 %s', async (_, log, shown) => {
  const seen = await play(pressAll('#row-1 .customer'), {
    answers: (server) => { server.on(SHEET(1), () => text(sheet(1, { top: AS_BOX }))); server.on(AS_LOG, log); },
  });
  expect(at(seen, -1).querySelector('.foms-ship-sheet__aslog')?.innerHTML).toBe(shown);
});

it('AS 기록 주소가 비었으면 묻지 않고, 기록이 오기 전에 닫으면 버린다', async () => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    await pressAll('#row-1 .customer', '#row-2 .customer', '#outside')(watch);
    await watch.step(() => slow.send(text(CHART)));
  }, {
    answers: (server) => {
      slow = delayed();
      server.on(SHEET(1), () => text(sheet(1, { top: '<div data-ship-as-log-url=""></div>' })));
      server.on(SHEET(2), () => text(sheet(2, { top: AS_BOX })));
      server.on(AS_LOG, () => slow.reply);
    },
  });
  expect(seen.requests.map(({ path }) => path)).toEqual(['/erp/shipment/tablet-sheet/1', '/erp/shipment/tablet-sheet/2', '/erp/as/timeline/1']);
  expect(at(seen, -1).querySelector(BODY)?.innerHTML).toBe('');
});

it('위아래 화살표로 앞뒤 줄을 보고, 끝에서는 그대로 있고, Esc 로 닫는다', async () => {
  const seen = await play(async (watch) => {
    await key(watch, 'ArrowDown');
    await watch.press('#row-1 .customer');
    for (const name of ['ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowDown', 'ArrowUp', 'Enter', 'Escape']) await key(watch, name);
  });
  expect(openRows(seen)).toEqual(['', '', 'row-1', 'row-1', 'row-2', 'row-3', 'row-3', 'row-2', 'row-2', '']);
  expect(seen.calls.filter(([kind]) => kind === 'key').map((call) => call[2])).toEqual([false, false, true, true, false, true, false, false]);
  expect(seen.calls.filter(([kind]) => kind === 'scroll')).toEqual(['row-2', 'row-3', 'row-2'].map((id) => ['scroll', id, { block: 'nearest' }]));
});

it('칸에 글을 적는 동안에는 화살표로 옮기지 않지만 Esc 로는 닫는다', async () => {
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    watch.find('[data-tablet-assign-time]').focus();
    await key(watch, 'ArrowDown');
    await key(watch, 'Escape');
  });
  expect(openRows(seen)).toEqual(['', 'row-1', 'row-1', '']);
});

it('화면이 바뀌면 창을 닫고, 새 화면에서도 한 번 누르면 한 번만 받는다', async () => {
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    await watch.step(() => swap(board()));
    await watch.press('#row-2 .customer');
    await watch.step(() => swap(board()));
    await watch.press('#row-3 .customer');
    await key(watch, 'ArrowUp');
    await watch.press('#row-2 .customer');
  });
  expect(openRows(seen)).toEqual(['', 'row-1', '', 'row-2', '', 'row-3', 'row-2', '']);
  expect(seen.requests).toHaveLength(4);
  expect(at(seen, -1).querySelectorAll(DRAWER)).toHaveLength(1);
});

it('다른 화면으로 떠나면 창을 닫고 더는 듣지 않는다', async () => {
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    await watch.step(() => swap(null));
    await watch.press('#elsewhere');
    await key(watch, 'ArrowDown');
  });
  expect(openRows(seen)).toEqual(['', 'row-1', '', '', '']);
});

it('화면은 그대로인데 연 줄만 다시 그려졌으면 창을 닫고, 줄이 그대로면 두어 둔다', async () => {
  const swapped = () => document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
  const seen = await play(async (watch) => {
    await watch.press('#row-1 .customer');
    await watch.step(swapped);
    await watch.step(() => { watch.find('#row-1').remove(); swapped(); });
    await watch.press('#row-2 .customer');
  });
  expect(openRows(seen)).toEqual(['', 'row-1', 'row-1', '', 'row-2']);
});
