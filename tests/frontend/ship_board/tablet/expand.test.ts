/** 접힌 제품명을 눌러 품목 줄로 펼치고 다시 접는다. */
import { expect, it } from 'vitest';
import type { Row } from '../item-workers/scenes';
import { act, tablet, textIn } from '../item-workers/scenes';
import { CELL, OURS, swap, tap, useNameBoardScreens } from './scenes';

const play = useNameBoardScreens();
const ROWS: Row[] = [['a', '붙박이장', 10, ['김철수', '모르는 사람']], ['b', '화장대', 4.5, ['김철수', '모르는 사람']]];
const EXPAND = '[data-ship-expand]';
const COLLAPSE = '[data-ship-collapse]';

it('제품명을 누르면 품목 줄로 펼치고, 다시 누르면 처음 모습으로 접는다', async () => {
  const seen = await play(tablet(ROWS), async (watch) => {
    await tap(watch, `${EXPAND}`);
    await tap(watch, `${COLLAPSE} .ship-iw-line`);
    await tap(watch, EXPAND);
  });
  expect(textIn(seen.steps[1], COLLAPSE)).toBe('붙박이장화장대');
  expect(seen.steps[2]).toBe(seen.steps[0]);
  expect(seen.steps[3]).toBe(seen.steps[1]);
});

it('다른 줄을 펼치면 앞에 펼친 줄은 접힌다', async () => {
  const two = `<div id="one">${tablet(ROWS)}</div><div id="two">${tablet(ROWS)}</div>`;
  const seen = await play(two, async (watch) => {
    await tap(watch, `#one ${EXPAND}`);
    await tap(watch, `#two ${EXPAND}`);
  });
  expect([textIn(seen.html, `#one ${COLLAPSE}`), textIn(seen.html, `#two ${COLLAPSE}`)]).toEqual(['(없음)', '붙박이장화장대']);
});

it.each([
  ['품목이 하나인', tablet(ROWS.slice(0, 1))],
  ['시공자 칸이 없는', tablet(ROWS).replace('data-ship-worker-cell', '')],
  ['표 줄 밖에 있는', '<button data-ship-expand>제품</button>'],
])('%s 제품명은 눌러도 펼치지 않는다', async (_, markup) => {
  const seen = await play(markup, (watch) => tap(watch, EXPAND));
  expect(seen.steps[1]).toBe(seen.steps[0]);
});

it.each([['없는', null], ['목록인', OURS]])('이름판 자료가 %s 화면에서도 펼친다', async (_, people) => {
  const seen = await play(tablet(ROWS, { people }), (watch) => tap(watch, EXPAND));
  expect(textIn(seen.html, COLLAPSE)).toBe('붙박이장화장대');
});

it('펼친 줄의 시공자 칸을 누르면 판이 열리고, 닫으면 줄도 접힌다', async () => {
  const seen = await play(tablet(ROWS), async (watch) => {
    await tap(watch, EXPAND);
    await tap(watch, CELL);
    await tap(watch, act('close'));
  });
  expect(textIn(seen.steps[2], '.foms-ship-names__title')).toBe('홍길동 · 품목 2개');
  expect(textIn(seen.html, COLLAPSE)).toBe('(없음)');
});

it('화면이 바뀐 뒤에도 한 번 누르면 한 번 펼친다', async () => {
  const seen = await play(tablet(ROWS), async (watch) => {
    await tap(watch, EXPAND);
    await watch.step(() => swap(tablet(ROWS)));
    await tap(watch, EXPAND);
    await tap(watch, COLLAPSE);
  });
  expect(textIn(seen.steps[3], COLLAPSE)).toBe('붙박이장화장대');
  expect(seen.steps[4]).toBe(seen.steps[2]);
});

it('분할시공 배지와 다른 차수 글은 펼친 품목 줄 아래에 남는다', async () => {
  const split = '<span class="spl-b">분할 1차</span><span class="spl-note">2차 1/9 거울장 남음</span>';
  const seen = await play(tablet(ROWS).replace('붙박이장 외</button>', `붙박이장 외</button>${split}`), async (watch) => {
    await tap(watch, EXPAND);
    await tap(watch, COLLAPSE);
  });
  expect(textIn(seen.steps[1], COLLAPSE)).toBe('붙박이장화장대분할 1차2차 1/9 거울장 남음');
  expect(seen.steps[2]).toBe(seen.steps[0]);
});
