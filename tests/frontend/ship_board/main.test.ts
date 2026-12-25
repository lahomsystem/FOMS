/** 셸이 시작 파일을 처음부터 다시 돌려도, 처음 실린 것이 이어서 일하는지 본다. */
import { readFileSync } from 'node:fs';
import { expect, test, vi } from 'vitest';
import type { Server } from '../support/server';
import { delayed, json } from '../support/server';
import { bodies, save, saved, screen, SETTINGS, type } from './board/scenes';
import type { Seen, Watch } from './watched';
import { useHandClock, watched } from './watched';

useHandClock();

const OLD_FILE = 'static/js/shipment/shipment-dashboard.js';
const MARKUP = screen([{ id: 1, time: '10:00', workers: ['홍길동'] }]);
const TIME = '#row-1 .time input';

/** 셸처럼 새 묶음을 처음부터 다시 돌린다. */
async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/ship_board/main');
}

const runOld = (): Promise<void> => {
  new Function(readFileSync(OLD_FILE, 'utf8')).call(window);
  return Promise.resolve();
};

const notes = ({ calls }: Seen): unknown[][] => calls.filter(([name]) => name === '보냄' || name === '고를 값');

type Swap = (markup: string) => Promise<void>;

/** 옛 표 파일과 새 묶음 전체에 같은 일을 시킨다. 묶음에는 표 밖의 조각도 있어 저장한 것만 견준다. */
async function play(act: (watch: Watch, swap: Swap) => Promise<void>, answers: (server: Server) => void): Promise<Seen> {
  let run = runOld;
  const { before, after } = await watched({
    markup: `<main id="main-content">${MARKUP}</main>`,
    oldScripts: [],
    start: () => { run = runNew; },
    answers: (server) => {
      server.on(SETTINGS, () => json({ success: true, settings: {} }));
      answers(server);
    },
    act: async (watch) => {
      await run();
      await watch.step();
      await act(watch, async (markup) => {
        watch.find('#main-content').innerHTML = markup;
        document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
        document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
        if (markup === MARKUP) await run();
        await watch.step();
      });
      vi.clearAllTimers();
    },
  });
  expect(bodies(after)).toEqual(bodies(before));
  expect(notes(after)).toEqual(notes(before));
  return after;
}

test.each([['날짜를 옮겼다가', []], ['다른 탭에 다녀와서', ['<p>다른 화면</p>']]])(
  '%s 같은 칸을 고치면 앞 저장이 끝난 뒤에 보낸다', async (_, between) => {
    let slow = delayed();
    const seen = await play(async (watch, swap) => {
      await type(watch, TIME, '1시');
      for (const markup of [...between, MARKUP, MARKUP]) await swap(markup);
      await type(watch, TIME, '2시');
      watch.note('보냄', watch.calls.filter(([name, , method]) => name === 'fetch' && method === 'POST').length);
      await watch.step(() => slow.send(saved));
    }, (server) => {
      slow = delayed();
      const { reply } = slow;
      let asked = 0;
      server.on(save(1), () => (asked++ ? saved : reply));
    });
    expect(seen.calls).toContainEqual(['보냄', 1]);
    expect(bodies(seen)).toEqual([{ construction_time: '1시' }, { construction_time: '2시' }]);
  },
);

test('다음 화면에서 설정을 못 받으면 앞서 받아 둔 설정을 쓴다', async () => {
  const seen = await play(async (watch, swap) => {
    await swap(MARKUP);
    watch.note('고를 값', watch.find('#datalist-construction-time').innerHTML);
  }, (server) => {
    let asked = 0;
    server.on(SETTINGS, () => (asked++ ? json({ success: false }, 500) : json({ success: true, settings: { construction_time: ['오전 9시'] } })));
  });
  expect(seen.calls.find(([name]) => name === '고를 값')?.[1]).toContain('오전 9시');
});
