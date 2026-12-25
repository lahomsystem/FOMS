/** 여럿이 같이 작업하는 도면의 단추 칸이 옛것과 같은지 본다. */
import { describe, expect, it } from 'vitest';
import type { Cards } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { same, type Step } from './home-screen';

const swap = {
  'parts-crew': async () => { (await import('../../../frontend/production_floor/board/crew')).startCrew(); },
  'parts-finish': async () => { (await import('../../../frontend/production_floor/board/finish')).startFinish(); },
};
const CARD = '[data-pp-card]';
type Values = Record<string, string | object>;

/** 첫 카드의 값을 바꾸고 다시 그린다. 적지 않은 값은 비운다. */
const redraw = (values: Values): Step => () => {
  const card = need(document, CARD);
  const empty = { 'pp-block': '', 'pp-hands': 'cut assemble', 'pp-crew': '', 'pp-restart': '', 'pp-finish': '', 'picked-me': '0', 'done-me': '0', 'done-name': '', 'picked-day': '' };
  for (const [name, value] of Object.entries({ ...empty, ...values })) card.setAttribute(`data-${name}`, typeof value === 'string' ? value : JSON.stringify(value));
  (window as unknown as { FomsPartsCards: Cards }).FomsPartsCards.render(card);
};
const cells = (): (string | null)[] => (
  Array.from(document.querySelectorAll(`${CARD}:first-of-type .pp-actbox > *:not(.pp-why)`), (node) => node.textContent));

const taken = { n: 1, d: 0, me: 'none', who: '시험보조', head: '시험보조 작업\u00a0중', left: '시험보조', others_left: '시험보조' };
const halfDone = { n: 2, d: 1, me: 'none', who: '시험보조 · 시험반장', head: '시험보조 외\u00a01 작업\u00a0중', left: '시험보조', done: '시험반장', others_left: '시험보조' };
const VIEWS = [
  '', '깨진 값', taken, { ...taken, basic: '시험재단' }, halfDone, { ...halfDone, basic: '시험재단' }, { ...halfDone, me: 'done', left: '' },
  { ...halfDone, me: 'done' }, { n: 2, d: 2, me: 'done', who: '시험재단 외 1', done: '시험재단 외 1' },
  { n: 1, d: 1, me: 'none', done: '시험보조', basic: '시험재단' },
];

/** 카드가 가질 수 있는 모습을 모두 늘어놓는다. */
function everyLook(): Values[] {
  const looks: Values[] = [];
  for (const state of ['none', 'need', 'done', 'basic', '모름']) {
    for (const view of VIEWS) {
      for (const done of ['0', '1']) {
        const values = { state, 'pp-crew': view, 'done-me': done, 'picked-day': '2026-12-15' };
        looks.push(values, { ...values, 'done-name': '시험보조' });
      }
    }
    looks.push({ state, 'pp-restart': '다시 재단 시작' }, { state, 'pp-restart': '다시 재단 시작', 'pp-crew': { ...taken, me: 'held' } });
    looks.push({ state, 'pp-block': 'hold', 'done-name': '시험보조' }, { state, 'pp-finish': { run: '2공장 제작 완료' }, 'done-me': '1' }, { state, 'pp-finish': '깨진 값', 'done-name': '시험보조' });
  }
  return looks;
}

describe('카드의 단추 칸', () => {
  it.each(['board-cutter', 'board-lead', 'board-viewer', 'board-assembler', 'board-english', 'board-inspector', 'mine-cutter', 'crew-lead'])('%s 화면에서 어떤 모습이든 옛것처럼 그린다', async (page) => {
    const drawn: string[] = [];
    const drawAll: Step = () => {
      for (const look of everyLook()) {
        redraw(look)();
        // 빈 class 는 보이는 것도 동작도 아니라 견주지 않는다.
        drawn.push(`${JSON.stringify(look)} ${need(document, `${CARD} [data-pp-actbox]`).innerHTML.replace(/ class=""/g, '')}`);
      }
    };
    const seen = await same({ page, swap, steps: [drawAll] });
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
    expect(drawn.slice(drawn.length / 2)).toEqual(drawn.slice(0, drawn.length / 2));
    expect(new Set(drawn.map((one) => one.slice(one.indexOf('<')))).size).toBeGreaterThan(15);
  });

  it('남이 하는 재단에는 기본과 같이 작업을 함께 보인다', async () => {
    await same({ page: 'board-cutter', swap, steps: [redraw({ state: 'need', 'pp-crew': taken })] });
    expect(cells()).toEqual(['시험보조 작업\u00a0중›기본재단 같이\u00a0작업']);
  });

  it('반장에게는 남은 사람 몫까지 끝내는 단추를 보인다', async () => {
    await same({ page: 'board-lead', swap, steps: [redraw({ state: 'need', 'pp-crew': halfDone, 'done-me': '1' })] });
    expect(cells()).toEqual(['시험보조 외\u00a01 작업\u00a0중재단 1/2 완료›', '재단 완료', '재단 1/2 완료재단 완료 취소']);
  });

  it('내 몫만 끝낸 카드에는 남은 사람과 완료 취소를 보인다', async () => {
    await same({ page: 'board-cutter', swap, steps: [redraw({ state: 'need', 'pp-crew': { ...halfDone, me: 'done' }, 'done-me': '1' })] });
    expect(cells()).toEqual(['재단 1/2 완료 · 시험보조 작업 중', '재단 1/2 완료재단 완료 취소']);
  });

  it('기본으로 끝낸 재단에는 작업을 더할 수 있고, 다시 시작할 카드에는 단추 하나만 보인다', async () => {
    await same({ page: 'board-cutter', swap, steps: [redraw({ state: 'basic', 'done-name': '시험보조' })] });
    expect(cells()).toEqual(['기본시험보조재단 같이\u00a0작업']);
    await same({ page: 'board-lead', swap, steps: [redraw({ state: 'basic', 'done-name': '시험보조' })] });
    expect(cells()).toEqual(['기본 · 시험보조기본 취소같이\u00a0작업']);
    await same({ page: 'board-cutter', swap, steps: [redraw({ state: 'none', 'pp-restart': '다시 재단 시작' })] });
    expect(cells()).toEqual(['다시 재단 시작']);
  });

  it('기본과 같이 끝난 재단은 두 사람을 모두 적고, 검수가 끝난 카드에는 제작 완료를 붙인다', async () => {
    const both = { n: 1, d: 1, me: 'none', done: '시험보조', basic: '시험재단' };
    await same({ page: 'board-cutter', swap, steps: [redraw({ state: 'done', 'pp-crew': both })] });
    expect(cells()).toEqual(['재단 완료 · 시험보조 · 기본 시험재단']);
    await same({ page: 'board-inspector', swap, steps: [redraw({ state: 'done', 'done-me': '1', 'pp-finish': { run: '12/16 제작 완료' } })] });
    expect(cells()).toEqual(['검수 완료', '검수 완료\u00a0취소12/16 제작 완료']);
  });
});
