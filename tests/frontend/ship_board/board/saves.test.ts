/** 저장이 도는 동안 또 고친 값과 저장하지 못한 값. */
import { describe, expect, test, vi } from 'vitest';
import type { Server } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import { useHandClock } from '../watched';
import { bodies, mousePress, play, save, saved, screen, swap, type } from './scenes';

useHandClock();

const MARKUP = screen([{ id: 1, time: '10:00', managers: ['김철수', '이영희'], workers: ['홍길동'] }, { id: 2, workers: ['김철수'] }]);
const TIME = '#row-1 .time input';

/** 첫 저장의 답을 붙잡아 둔다. 옛것과 새것이 저마다 새로 받는다. */
let slow = delayed();

function holdFirst(server: Server): void {
  slow = delayed();
  const { reply } = slow;
  let asked = 0;
  server.on(save(1), () => (asked++ ? saved : reply));
}

describe('저장 줄 서기', () => {
  test('저장이 도는 동안 또 고치면 끝난 뒤에, 같은 칸은 마지막 값만 보낸다', async () => {
    const seen = await play({
      markup: MARKUP,
      answers: holdFirst,
      act: async (watch) => {
        for (const time of ['1시', '2시', '3시']) await type(watch, TIME, time);
        await type(watch, '#row-1 .manager input', '홍길동');
        watch.note('보냄', watch.calls.filter(([name]) => name === 'fetch').length);
        await watch.step(() => slow.send(saved));
        await type(watch, TIME, '4시');
      },
    });
    expect(seen.calls).toContainEqual(['보냄', 1]);
    expect(bodies(seen)).toEqual([
      { construction_time: '1시' }, { drawing_managers: ['홍길동', '이영희'] }, { construction_time: '3시' }, { construction_time: '4시' },
    ]);
  });

  test.each([
    ['거절', json({ success: false, message: '권한이 없습니다' }, 403)],
    ['판 번호가 어긋남', json({ success: false, message: '다른 사람이 먼저 고쳤습니다' }, 409)],
    ['200 인데 실패', json({ success: false })],
    ['JSON 이 아님', page(502)],
    ['200 인데 로그인 화면', page(200)],
    ['끊김', cut],
  ])('저장에 실패하면(%s) 기록만 남기고, 기다리던 값은 보낸다', async (_name, failure) => {
    const seen = await play({
      markup: MARKUP,
      answers: holdFirst,
      act: async (watch) => {
        await type(watch, TIME, '1시');
        await type(watch, TIME, '2시');
        await watch.step(() => slow.send(failure));
        await watch.wait(3000);
        watch.note('기록', vi.mocked(console.error).mock.calls.length);
        vi.mocked(console.error).mockClear();
      },
    });
    expect(bodies(seen)).toEqual([{ construction_time: '1시' }, { construction_time: '2시' }]);
    expect(seen.calls).toContainEqual(['기록', 1]);
  });

  test('지우기를 잇달아 두 번 눌러도 겹쳐 보내지 않는다', async () => {
    const seen = await play({
      markup: MARKUP,
      answers: holdFirst,
      act: async (watch) => {
        await watch.press('#row-1 .manager .btn-remove-shipment-text-row');
        await watch.press('#row-1 .manager .btn-remove-shipment-text-row');
        watch.note('보냄', watch.calls.filter(([name]) => name === 'fetch').length);
        await watch.step(() => slow.send(saved));
      },
    });
    expect(seen.calls).toContainEqual(['보냄', 1]);
    expect(bodies(seen)).toEqual([{ drawing_managers: ['이영희'] }, { drawing_managers: [] }]);
  });
});

describe('화면 옮겨 다니기', () => {
  test('다시 열어도 입력 칸을 떠날 때 한 번만 저장한다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        await watch.step(() => swap(MARKUP));
        await type(watch, TIME, '1시');
      },
    });
    expect(bodies(seen)).toEqual([{ construction_time: '1시' }]);
  });

  test('다시 열어도 한 번만 듣고, 앞 화면의 저장이 끝난 뒤에 보낸다', async () => {
    const seen = await play({
      markup: MARKUP,
      answers: holdFirst,
      act: async (watch) => {
        await type(watch, TIME, '1시');
        await watch.step(() => swap(MARKUP));
        await watch.step(() => swap(MARKUP));
        await type(watch, TIME, '2시');
        await mousePress(watch, '#row-1 .manager .btn-add-shipment-text-row');
        watch.note('줄', document.querySelectorAll('#row-1 .manager .shipment-text-row').length);
        watch.note('보냄', watch.calls.filter(([name]) => name === 'fetch').length);
        await watch.step(() => slow.send(saved));
      },
    });
    expect(seen.calls).toContainEqual(['줄', 3]);
    expect(bodies(seen)).toEqual([{ construction_time: '1시' }, { construction_time: '2시' }]);
  });
});
