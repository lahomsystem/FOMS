/** 셸이 시작 파일을 처음부터 다시 돌려도, 처음 실린 것이 이어서 일하는지 본다. */
import { readFileSync } from 'node:fs';
import { expect, test, vi } from 'vitest';
import type { Server } from '../support/server';
import { delayed, json } from '../support/server';
import { bodies, MENU, mousePress, save, saved, screen, SETTINGS, type } from './board/scenes';
import { pcTable, pickOf, SAVE, saved as loadSaved } from './item-load/scenes';
import { nameOf } from './item-workers/scenes';
import { done, grid, tap } from './tablet/scenes';
import type { Seen, Watch } from './watched';
import { useHandClock, watched } from './watched';

useHandClock();

const OLD_FILES = ['shipment-dashboard', 'ship-save-line', 'ship-item-load', 'ship-item-load-both', 'tablet-ship-assign-sep', 'ship-item-workers', 'tablet-ship-assign'];
const MARKUP = screen([{ id: 1, time: '10:00', workers: ['홍길동'] }]);
const TIME = '#row-1 .time input';
const TIME_LOAD = '#row-1 .time .shipment-btn-load-saved-text-row';

/** 셸처럼 새 묶음을 처음부터 다시 돌린다. */
async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/ship_board/main');
}

const runOld = (): Promise<void> => {
  for (const name of OLD_FILES) new Function(readFileSync(`static/js/shipment/${name}.js`, 'utf8')).call(window);
  return Promise.resolve();
};

const notes = ({ calls }: Seen): unknown[][] => calls.filter(([name]) => name === '보냄' || name === '고를 값');

type Swap = (markup: string) => Promise<void>;

/** 옛 파일들과 새 묶음 전체에 같은 일을 시킨다. 묶음에는 표 밖의 조각도 있어 저장한 것만 견준다. */
async function play(act: (watch: Watch, swap: Swap) => Promise<void>, answers: (server: Server) => void, first = MARKUP): Promise<Seen> {
  let run = runOld;
  const { before, after } = await watched({
    markup: `<main id="main-content">${first}</main>`,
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
        if (markup === first) await run();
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

test('저장이 끝나기 전에 다른 날에 다녀와 상차를 또 누르면, 앞 저장이 끝난 뒤 새 판 번호로 보낸다', async () => {
  const table = pcTable({ 1: [['a', 1], ['b', 2]] });
  let slow = delayed();
  const seen = await play(async (watch, swap) => {
    await watch.press(pickOf('b', 1));
    for (const markup of [MARKUP, table]) await swap(markup);
    await watch.press(pickOf('a', 2));
    watch.note('보냄', watch.calls.filter(([name, , method]) => name === 'fetch' && method === 'POST').length);
    await watch.step(() => slow.send(loadSaved({ a: 1, b: 1 })));
  }, (server) => {
    slow = delayed();
    const { reply } = slow;
    let asked = 0;
    server.on(SAVE, () => (asked++ ? loadSaved({ a: 2, b: 1 }, { version: 9 }) : reply));
  }, table);
  expect(seen.calls).toContainEqual(['보냄', 1]);
  expect(bodies(seen)).toEqual([{ item_load: { b: 1 }, settings_version: 7 }, { item_load: { a: 2 }, settings_version: 8 }]);
  expect(seen.html).toContain('data-version="9"');
});

test('이름판은 화면이 바뀌면 닫히므로, 저장하는 동안 다른 날에 다녀와 다시 골라도 앞 저장이 끝난 뒤에 고를 때의 번호로 보낸다', async () => {
  const table = `<div class="erp-dashboard-shipment">${grid(['김철수'])}</div>`;
  let slow = delayed();
  const seen = await play(async (watch, swap) => {
    await tap(watch, '#cell-1');
    await tap(watch, nameOf('이영희'));
    for (const markup of [MARKUP, table]) await swap(markup);
    await tap(watch, '#cell-1');
    if (document.querySelector(nameOf('이영희'))) await tap(watch, nameOf('이영희'));
    watch.note('보냄', watch.calls.filter(([name, , method]) => name === 'fetch' && method === 'POST').length);
    await watch.step(() => slow.send(done()));
  }, (server) => {
    slow = delayed();
    const { reply } = slow;
    let asked = 0;
    server.on(SAVE, () => (asked++ ? done({ version: 9 }) : reply));
  }, table);
  const both = { construction_workers: ['김철수', '이영희'], settings_version: 7 };
  expect(seen.calls).toContainEqual(['보냄', 1]);
  expect(bodies(seen)).toEqual([both, both]);
});

test.each([['못 받으면', () => json({ success: false }, 500)], ['아직 못 받았으면', () => delayed().reply]])(
  '다음 화면에서 설정을 %s [불러오기] 목록에 앞서 받아 둔 설정이 나온다', async (_, answer) => {
    const seen = await play(async (watch, swap) => {
      await swap(MARKUP);
      watch.note('고를 값', watch.find('#datalist-construction-time').innerHTML);
      await mousePress(watch, TIME_LOAD);
      watch.note('고를 값', [...watch.find(MENU).children].map((item) => item.textContent));
    }, (server) => {
      let asked = 0;
      server.on(SETTINGS, () => (asked++ ? answer() : json({ success: true, settings: { construction_time: ['오전', '오후', '종일'] } })));
    });
    expect(seen.calls.filter(([name]) => name === '고를 값').slice(-1)[0]?.[1]).toEqual(['오전', '오후', '종일']);
  },
);
