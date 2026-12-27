/** 이름판에서 이름을 누르면 바로 저장한다. */
import { expect, it, vi } from 'vitest';
import { cut, delayed, json, page } from '../../support/server';
import type { Reply } from '../../support/server';
import type { Row } from '../item-workers/scenes';
import { SAVE, act, nameOf, phone, saved, tablet, textIn, whoIn } from '../item-workers/scenes';
import type { Seen, Watch } from '../watched';
import { CELL, done, grid, swap, tap, useNameBoardScreens, withShell, writeAndAdd, writeAndEnter } from './scenes';

const play = useNameBoardScreens();
const PANEL = '.foms-ship-names';
const MSG = `${PANEL}__msg`;
const ROWS: Row[] = [['a', '붙박이장', 10, ['김철수']], ['b', '화장대', 4.5, ['김철수']]];

const bodies = ({ requests }: Seen): unknown[] => requests.map(({ body }) => body);
const refreshes = ({ calls }: Seen): unknown[] => calls.filter(([kind]) => kind === 'reload' || kind === 'navigate').map(([kind]) => kind);
const always = (reply: Reply) => (server: { on: (route: string, reply: Reply) => void }): void => server.on(SAVE, reply);

/** 첫 칸을 열고 차례로 누른다. */
const openAnd = (...selectors: string[]) => async (watch: Watch): Promise<void> => {
  await tap(watch, '#cell-1');
  for (const selector of selectors) await tap(watch, selector);
};

it('이름을 누르면 저장하고 칸과 건수를 고친 뒤, 닫으면 화면을 다시 받는다', async () => {
  const seen = await play(grid(['김철수']), openAnd(nameOf('이영희'), act('close')), always(() => done()));
  expect(bodies(seen)).toEqual([{ construction_workers: ['김철수', '이영희'], settings_version: 7 }]);
  expect(textIn(seen.steps[2], '#cell-1')).toBe('김철수이영희');
  expect(textIn(seen.steps[2], `${nameOf('이영희')} small`)).toBe('2건 · 9.0자');
  expect(textIn(seen.steps[2], `${nameOf('김철수')} small`)).toBe('1건 · 3.0자');
  expect(refreshes(seen)).toEqual(['reload']);
});

it('셸이 있으면 셸로 다시 받고, 저장한 뒤 다른 칸을 누르면 판을 새로 열지 않는다', async () => {
  const seen = await play(grid(['김철수']), async (watch) => {
    withShell(watch);
    await openAnd(nameOf('김철수'), '#cell-2')(watch);
  }, always(() => done()));
  expect(refreshes(seen)).toEqual(['navigate']);
  expect(textIn(seen.steps[2], '#cell-1')).toBe('＋ 시공자');
  expect(textIn(seen.html, PANEL)).toBe('(없음)');
});

it('고칠 때마다 새 판 번호를 보내고, 세 명부터는 나머지를 수로 적는다', async () => {
  let version = 7;
  const seen = await play(grid(['김철수']), async (watch) => {
    version = 7;
    await openAnd(nameOf('이영희'))(watch);
    await writeAndAdd(watch, ' 새 사람 <1> ');
    await writeAndEnter(watch, '넷째');
    await writeAndEnter(watch, '넷째');
    await writeAndAdd(watch, '  ');
  }, always(() => { version += 1; return done({ version }); }));
  expect(seen.requests.map(({ body }) => (body as { settings_version: number }).settings_version)).toEqual([7, 8, 9]);
  expect(textIn(seen.html, '#cell-1')).toBe('김철수이영희 외 2');
  expect(textIn(seen.html, `${nameOf('넷째')} small`)).toBe('1건 · 1.5자');
});

it('외주를 넣으면 옛 규칙대로 갈아 끼우고 건수만 센다', async () => {
  const seen = await play(grid(['김철수']), openAnd(nameOf('외주 갑'), nameOf('이영희'), nameOf('협력사 을')), always(() => done()));
  expect(bodies(seen)).toMatchObject([['외주 갑'], ['이영희'], ['협력사 을']].map((names) => ({ construction_workers: names })));
  expect(textIn(seen.html, `${nameOf('협력사 을')} small`)).toBe('2건');
});

it('AS 줄에 외주가 들어 있으면 우리 이름을 앞에 두고 저장한다', async () => {
  const seen = await play(grid(['외주 갑'], { more: 'data-is-as="1"' }), openAnd(nameOf('김철수'), nameOf('외주 갑')), always(() => done()));
  expect(bodies(seen)).toMatchObject([{ construction_workers: ['김철수', '외주 갑'] }, { construction_workers: ['김철수'] }]);
});

it('쉬는 사람은 누를 수 없고, 비우기는 든 사람이 있을 때만 저장한다', async () => {
  const seen = await play(grid(['김철수']), openAnd(nameOf('홍길동'), act('clear'), act('clear')), always(() => done()));
  expect(bodies(seen)).toEqual([{ construction_workers: [], settings_version: 7 }]);
});

it('열 명이 차면 더 넣지 않고 알린다', async () => {
  const ten = Array.from({ length: 10 }, (_, i) => `사람 ${i}`);
  const seen = await play(grid(ten), openAnd(nameOf('김철수')));
  expect(textIn(seen.html, MSG)).toBe('한 줄에 10명까지 넣을 수 있어요');
});

it.each([
  ['품목 참조가 적힌 칸이면 그 품목만', { more: 'data-item-ref="r1"' }, { item_workers: { r1: ['김철수'] }, settings_version: 7 }],
  ['본 시공자를 보이는 줄이면 본 시공자만', { around: 'data-ship-main-row' }, { construction_workers: ['김철수'], settings_version: 7, main_row: true }],
])('%s 고친다', async (_, options, body) => {
  const seen = await play(grid([], options), openAnd(nameOf('김철수')), always(() => done()));
  expect(bodies(seen)).toEqual([body]);
});

it('판 번호가 비었으면 보내지 않고, 답에 자료가 없어도 저장한 것으로 본다', async () => {
  const seen = await play(grid([]).replace(/data-version="7"/g, 'data-version=""'), openAnd(nameOf('김철수'), act('close')), always(() => json({ success: true })));
  expect(bodies(seen)).toEqual([{ construction_workers: ['김철수'] }]);
  expect(refreshes(seen)).toEqual(['reload']);
});

it('브라우저가 열쇠를 만들지 못하면 때와 난수로 만든다', async () => {
  vi.stubGlobal('crypto', {});
  const seen = await play(grid([]), openAnd(nameOf('김철수')), always(() => done()));
  expect(seen.calls.find(([kind]) => kind === 'fetch')?.[5]).toMatchObject({ 'Idempotency-Key': 'ship' });
});

it.each<[string, Reply, string]>([
  ['까닭이 있는 거절', () => json({ success: false, message: '이미 확정됨' }, 400), '오류: 이미 확정됨'],
  ['까닭이 없는 거절', () => json({ success: false }), '오류: 저장 실패'],
  ['빈 답', () => json(null), '오류: 저장 실패'],
  ['권한 없음', () => json({ success: false }, 403), '권한이 없습니다.'],
  ['까닭이 있는 권한 없음', () => json({ success: false, message: '보기만 됩니다' }, 403), '보기만 됩니다'],
  ['JSON 이 아닌 답', () => page(500), '오류: 서버 응답 형식 오류'],
  ['끊긴 연결', () => cut, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
])('%s: 까닭을 판에 적고, 닫아도 다시 받지 않는다', async (_, reply, text) => {
  const seen = await play(grid(['김철수']), openAnd(nameOf('이영희'), act('close')), always(reply));
  expect(textIn(seen.steps[2], MSG)).toBe(text);
  expect(textIn(seen.steps[2], '#cell-1')).toBe('칸');
  expect(refreshes(seen)).toEqual([]);
});

it('다른 사람이 먼저 고쳤으면 알리고 1.2초 뒤 닫아 다시 받는다', async () => {
  const seen = await play(grid(['김철수']), async (watch) => {
    await openAnd(nameOf('이영희'))(watch);
    await watch.wait(1000);
    await watch.wait(300);
  }, always(() => json({ success: false }, 409)));
  expect(textIn(seen.steps[3], MSG)).toBe('다른 사람이 먼저 고쳤어요. 다시 받을게요');
  expect(textIn(seen.steps[4], PANEL)).toBe('(없음)');
  expect(refreshes(seen)).toEqual(['reload']);
});

it('어긋난 뒤 직원이 먼저 닫고 다른 판을 열었으면 그 판은 닫지 않는다', async () => {
  const seen = await play(grid(['김철수']), async (watch) => {
    await openAnd(nameOf('이영희'), act('close'), '#cell-2')(watch);
    await watch.wait(1300);
  }, always(() => json({ success: false }, 409)));
  expect(textIn(seen.html, PANEL)).not.toBe('(없음)');
});

it('저장하는 동안 또 누르면 보내지 않고, 답이 오면 다시 누를 수 있다', async () => {
  let answer = delayed();
  const seen = await play(grid([]), async (watch) => {
    await openAnd(nameOf('김철수'), nameOf('이영희'))(watch);
    const first = answer;
    answer = delayed();
    await watch.step(() => first.send(done()));
    await tap(watch, nameOf('이영희'));
    const second = answer;
    answer = delayed();
    await watch.step(() => second.send(done()));
  }, always(() => answer.reply));
  expect(seen.requests).toHaveLength(2);
  expect(textIn(seen.steps[2], `${PANEL}.is-busy`)).not.toBe('(없음)');
});

it.each<[string, () => Response, string]>([
  ['저장됨', done(), ''],
  ['어긋남', json({}, 409), '(없음)'],
  ['거절', json({ message: '안 됨' }), '오류: 안 됨'],
  ['끊김', cut, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
])('판을 닫고 다른 판을 연 뒤 앞 답(%s)이 오면 옛 화면처럼 새 판에 적는다', async (_, late, text) => {
  let answer = delayed();
  const seen = await play(grid([]), async (watch) => {
    await openAnd(nameOf('김철수'), '#cell-2')(watch);
    const first = answer;
    answer = delayed();
    await watch.step(() => first.send(late));
    await watch.wait(1300);
  }, always(() => answer.reply));
  expect(textIn(seen.html, MSG)).toBe(text);
});

it('저장하는 사이 화면이 바뀌면 새 화면에서도 한 번씩만 저장한다', async () => {
  let answer = delayed();
  const seen = await play(grid([]), async (watch) => {
    await openAnd(nameOf('김철수'))(watch);
    await watch.step(() => swap(grid(['이영희'])));
    const first = answer;
    answer = delayed();
    await watch.step(() => first.send(done()));
    await openAnd(nameOf('김철수'))(watch);
    const second = answer;
    answer = delayed();
    await watch.step(() => second.send(done()));
  }, always(() => answer.reply));
  expect(seen.requests).toHaveLength(2);
});

it('품목 둘인 주문을 태블릿에서 열어 함께 고치고 닫으면 다시 받는다', async () => {
  const seen = await play(tablet(ROWS), async (watch) => {
    await tap(watch, CELL);
    await tap(watch, '[data-iw-chk="1"]');
    await tap(watch, nameOf('이영희'));
    await tap(watch, act('clear'));
    await tap(watch, act('close'));
  }, always(({ body }) => saved((body as { item_workers: Record<string, string[]> }).item_workers)));
  expect(bodies(seen)[0]).toMatchObject({ settings_version: 7, item_workers: { a: ['김철수', '이영희'] } });
  expect(whoIn(seen.html)).toEqual([[], ['김철수']]);
  expect(refreshes(seen)).toEqual(['reload']);
});

it('품목 칸은 답이 오기 전에 또 누르면 옛 화면처럼 같은 판 번호로 한 번 더 보낸다', async () => {
  let answer = delayed();
  const seen = await play(tablet(ROWS), async (watch) => {
    await tap(watch, CELL);
    await tap(watch, nameOf('이영희'));
    const first = answer;
    answer = delayed();
    await tap(watch, nameOf('이영희'));
    await watch.step(() => first.send(saved({ a: ['김철수', '이영희'], b: ['김철수', '이영희'] })));
    const second = answer;
    answer = delayed();
    await watch.step(() => second.send(json({}, 409)));
  }, always(() => answer.reply));
  expect(bodies(seen)).toMatchObject([{ settings_version: 7 }, { settings_version: 7 }]);
});

it('휴대폰에서는 저장하고 닫으면 세부 창에 알린다', async () => {
  const seen = await play(phone(ROWS), async (watch) => {
    await tap(watch, CELL);
    await tap(watch, nameOf('이영희'));
    await tap(watch, act('close'));
  }, always(() => saved({ a: ['김철수', '이영희'], b: ['김철수', '이영희'] })));
  expect(seen.calls).toContainEqual(['phone saved']);
  expect(refreshes(seen)).toEqual([]);
});
