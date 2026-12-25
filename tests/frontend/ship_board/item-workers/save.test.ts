/** 품목 시공자 저장이 안 되었을 때 · 저장하는 동안 · 저장한 뒤 품목 참조가 바뀌었을 때. */
import { describe, expect, it } from 'vitest';
import { comeBack, goElsewhere } from '../leaving';
import { startItemLoad } from '../../../../frontend/ship_board/item-load/pick';
import { announceMovedRefs } from '../../../../frontend/ship_board/item-workers/refs-event';
import { startItemWorkers } from '../../../../frontend/ship_board/item-workers/pick';
import type { Server } from '../../support/server';
import { cut, delayed, json, page, startServer } from '../../support/server';
import type { Row } from './scenes';
import { SAVE, act, cellOf, checkOf, checkedIn, lastCall, nameOf, pcTable, phone, saved, single, textIn, useWorkerScreens, whoIn, writtenIn } from './scenes';

const run = useWorkerScreens();
const rows: Row[] = [['a', '붙박이장', 8, ['김철수']], ['b', '화장대', 6, ['이영희']]];
const message = (html?: string): string => textIn(html, '.foms-ship-names__msg');
/** 일부러 늦추는 답. 다 쓰면 바로 답한다. */
const replies: ReturnType<typeof delayed>[] = [];
const late = (): ReturnType<typeof delayed> => {
  const reply = delayed();
  replies.push(reply);
  return reply;
};
const inTurn = (server: Server): void => server.on(SAVE, ({ body }) =>
  replies.shift()?.reply ?? saved((body as { item_workers: Record<string, string[]> }).item_workers, { version: 9 }));

describe('저장하지 못하면', () => {
  it.each([
    ['서버가 물리친 까닭', json({ success: false, message: '이미 나간 주문이에요' }, 400), '오류: 이미 나간 주문이에요'],
    ['까닭 없는 거절', json({ success: false }), '오류: 저장 실패'],
    ['권한이 없다는 답', json({}, 403), '권한이 없습니다.'],
    ['JSON 이 아닌 답', page(500), '오류: 서버 응답 형식 오류'],
    ['끊긴 인터넷', cut, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
  ])('%s을 적고, 칸은 그대로 두며, 다시 누르면 또 보낸다', async (_, reply, text) => {
    const seen = await run(pcTable(rows), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
      await watch.press(nameOf('홍길동'));
      await watch.press(act('close'));
    }, (server) => server.on(SAVE, () => reply));
    expect(message(seen.steps[2])).toBe(text);
    expect(seen.requests).toHaveLength(2);
    expect(whoIn(seen.html)).toEqual([['김철수'], ['이영희']]);
    expect(seen.html).toContain('data-version="7"');
    expect(seen.calls.map(([name]) => name)).not.toContain('reload');
  });

  it('다른 사람이 먼저 고쳤으면 알린 뒤 판을 닫고 다시 받는다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
      await watch.wait(1300);
    }, (server) => server.on(SAVE, () => json({ success: false }, 409)));
    expect(message(seen.steps[2])).toBe('다른 사람이 먼저 고쳤어요. 다시 받을게요');
    expect(seen.html).not.toMatch(/foms-ship-names|is-picked/);
    expect(lastCall(seen)).toEqual(['reload']);
    expect(whoIn(seen.html)).toEqual([['김철수'], ['이영희']]);
  });
});

describe('저장하는 동안', () => {
  it('이름을 두 번 누르면 두 번 다 같은 판 번호로 보낸다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      const [first, second] = [late(), late()];
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
      await watch.press(nameOf('홍길동'));
      await watch.step(() => first.send(saved({ a: ['김철수', '홍길동'] })));
      await watch.step(() => second.send(json({ success: false }, 409)));
    }, inTurn);
    expect(seen.requests).toMatchObject([{ body: { settings_version: 7 } }, { body: { settings_version: 7 } }]);
    expect(seen.steps[2]).toContain('is-busy');
    expect(whoIn(seen.html)).toEqual([['김철수', '홍길동'], ['이영희']]);
  });

  it('체크를 바꿔도 보낸 품목만 고친다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      const first = late();
      await watch.press(cellOf(1));
      await watch.press(nameOf('홍길동'));
      await watch.press(checkOf(0));
      await watch.step(() => first.send(saved({})));
    }, inTurn);
    expect(seen.requests).toMatchObject([{ body: { item_workers: { b: ['이영희', '홍길동'] } } }, { body: { item_workers: { a: ['이영희'] } } }]);
    expect(checkedIn(seen.html)).toEqual([0, 1]);
    expect(whoIn(seen.html)).toEqual([['이영희'], ['이영희', '홍길동']]);
  });

  it('판을 닫으면 답이 와도 칸을 고치지 않는다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      const first = late();
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
      await watch.press(act('close'));
      await watch.press(cellOf(1));
      await watch.step(() => first.send(saved({ a: ['김철수', '홍길동'] })));
    }, inTurn);
    expect(whoIn(seen.html)).toEqual([['김철수'], ['이영희']]);
    expect(checkedIn(seen.html)).toEqual([1]);
    expect(seen.html).toContain('data-version="8"');
  });
});

describe('저장한 뒤', () => {
  it('닫으면 화면을 다시 받는다. 휴대폰은 세부 창에 알린다', async () => {
    const save = async (markup: string) => run(markup, async (watch) => {
      document.addEventListener('foms:ship-phone-edit-saved', () => watch.note('세부 창'));
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
      await watch.press(act('close'));
    }, inTurn);
    expect(lastCall(await save(pcTable(rows)))).toEqual(['reload']);
    expect(lastCall(await save(phone(rows)))).toEqual(['세부 창']);
  });

  it('바뀐 품목 참조를 칸과 열린 판에 적고, 다음 저장부터 새 참조로 보낸다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      const first = late();
      document.addEventListener('foms:ship-refs-changed', ({ detail }) => watch.note('참조', detail));
      await watch.press(cellOf(0));
      await watch.press(nameOf('홍길동'));
      await watch.step(() => first.send(saved({ 'a-새': ['김철수', '홍길동'] }, { item_refs: { a: 'a-새' } })));
      await watch.press(nameOf('이영희'));
    }, inTurn);
    expect(seen.calls).toContainEqual(['참조', { orderId: '1', refs: { a: 'a-새' } }]);
    expect(seen.requests[1]).toMatchObject({ body: { item_workers: { 'a-새': ['김철수', '홍길동', '이영희'] }, settings_version: 8 } });
    expect(writtenIn(seen.html)[0]?.map(([ref]) => ref)).toEqual(['a-새', 'b']);
  });

  it('한 품목만 고치는 칸의 참조도 바꾸고, 판 번호가 없는 답이면 번호를 그대로 둔다', async () => {
    const seen = await run(single(['김철수'], 'data-item-ref="a"'), async (watch) => {
      await watch.press('[data-ship-worker-cell]');
      await watch.press(nameOf('이영희'));
    }, (server) => server.on(SAVE, () => json({ success: true, data: { item_refs: { a: 'a-새' } } })));
    expect(seen.requests).toMatchObject([{ body: { item_workers: { a: ['김철수', '이영희'] } } }]);
    expect(seen.html).toContain('data-item-ref="a-새"');
    expect(seen.html).toContain('data-version="7"');
  });

  it('상차 단추가 참조를 바꾸면 시공자 칸도 따라 바뀐다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      await watch.press(cellOf(0));
      await watch.step(() => { announceMovedRefs('1', { b: 'b-새' }); });
      await watch.press(checkOf(1));
    }, inTurn);
    expect(seen.requests).toMatchObject([{ body: { item_workers: { 'b-새': ['김철수'] } } }]);
  });

  it('바뀐 참조를 상차 단추도 새 조각끼리 주고받는다', async () => {
    document.body.innerHTML = pcTable(rows);
    startItemLoad(document.body.firstElementChild as HTMLElement);
    announceMovedRefs('1', { a: 'a-새' });
    announceMovedRefs('1', {});
    expect(document.querySelector('[data-load-pick]')?.getAttribute('data-load-ref')).toBe('a-새');
    document.body.innerHTML = '';
  });
});

it('다른 탭에서는 계속 듣고, 새 출고 화면이 오면 그만 듣는다', () => {
  startServer();
  document.body.innerHTML = pcTable(rows);
  const root = document.body.firstElementChild as HTMLElement;
  startItemWorkers(root);
  const left = document.createElement('aside');
  left.innerHTML = root.innerHTML;
  document.body.append(left);
  const firstRef = (): unknown => writtenIn(left.innerHTML)[0]?.[0]?.[0];
  goElsewhere(root);
  announceMovedRefs('1', { a: 'a-새' });
  expect(firstRef()).toBe('a-새');
  comeBack();
  announceMovedRefs('1', { 'a-새': 'a-또' });
  expect(firstRef()).toBe('a-새');
  document.body.innerHTML = '';
});
