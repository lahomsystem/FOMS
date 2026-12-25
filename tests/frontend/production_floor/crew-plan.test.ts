/** 여럿이 같이 작업하는 도면의 창 글과, 카드에 사람을 적는 일이 옛것과 같은지 본다. */
import { describe, expect, it } from 'vitest';
import type { Crew, CrewView, ModalPlan } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { cardOf, keyOf, MATE, ME, modalText, press, run, saved } from './board-parts-scene';
import { changed, click, refuse, same, sentOf, type Step } from './home-screen';

const swap = { 'parts-crew': async () => { (await import('../../../frontend/production_floor/board/crew')).startCrew(); } };
const crew = (): Crew => (window as unknown as { FomsPartsCrew: Crew }).FomsPartsCrew;

const helper = { uid: 15, name: '시험보조', subj: '시험보조가', at: '2026-12-15T04:10:00+00:00', day: '2026-12-15', swap: '시험재단', drop: '시험재단' };
const cutter = { uid: 13, name: '시험재단', subj: '시험재단이', at: '2026-12-16T00:05:00+00:00', day: '2026-12-16', swap: '시험재단', drop: '시험보조' };
const lead = { uid: 17, name: '시험반장', subj: '시험반장이', at: '2026-12-01T00:05:00+00:00', day: '2026-12-01', swap: '시험재단', drop: '시험보조' };
const base = { who: '시험보조 외 1', who_subj: '시험보조 외 1명이', at: helper.at, day: helper.day, join: '시험보조 외 1 · 시험재단', others_left: '시험보조', others_left_subj: '시험보조가', left: '시험보조' };
const VIEWS: CrewView[] = [
  {}, { n: 1, me: 'none' }, { ...base, n: 1, d: 0, me: 'none', people: [helper] }, { ...base, n: 1, d: 0, me: 'held', people: [cutter], others_left: '' },
  { ...base, n: 1, d: 0, me: 'held', people: [lead], at: cutter.at, day: cutter.day },
  { ...base, n: 2, d: 0, me: 'held', people: [helper, cutter] }, { ...base, n: 2, d: 0, me: 'held', people: [helper, lead] },
  { ...base, n: 3, d: 1, me: 'none', people: [helper, cutter, { ...lead, done: true }], done: '시험반장' },
  { ...base, n: 2, d: 1, me: 'held', people: [cutter, { ...helper, done: true }], done: '시험보조' },
  { ...base, n: 2, d: 1, me: 'done', people: [helper, { ...cutter, done: true }], done: '시험재단' },
  { ...base, n: 1, d: 1, me: 'done', once: true, people: [{ ...cutter, done: true }], done: '시험재단' },
  { ...base, n: 2, d: 2, me: 'none', people: [{ ...helper, done: true }, { ...cutter, done: true }], done: '시험보조 외 1' },
];

type Found = [action: string, state: string, view: number, plan: ModalPlan | null];

/** 할 일 · 상태 · 사람을 모두 짝지어 창 글을 받는다. */
const askAll = (found: Found[]): Step => () => {
  const card = need(document, '[data-pp-card]');
  for (const by of ['', '시험보조']) {
    card.setAttribute('data-done-name', by);
    for (const state of ['none', 'need', 'done', 'basic']) {
      card.setAttribute('data-state', state);
      VIEWS.forEach((view, index) => {
        card.setAttribute('data-pp-crew', JSON.stringify(view));
        for (const action of ['take', 'basic', 'join', 'takeover', 'held', 'done', 'release', 'undo', 'check']) found.push([action, state, index, crew().plan(action, card)]);
      });
    }
  }
};

async function plans(page: string): Promise<(action: string, state: string, view: number) => ModalPlan | null | undefined> {
  const found: Found[] = [];
  await same({ page, swap, steps: [askAll(found)] });
  const now = found.slice(found.length / 2);
  expect(now).toEqual(found.slice(0, found.length / 2));
  return (...wanted) => now.find((one) => wanted.every((value, index) => one[index] === value))?.[3];
}

describe('확인 창의 글', () => {
  it('파트 직원에게 옛것처럼 묻는다', async () => {
    const plan = await plans('board-cutter');
    expect(plan('join', 'need', 2)?.note).toBe('시험보조 외 1명이 어제부터 작업 중인 도면이에요. 같이 작업하면 두 사람 모두 [재단 완료]를 눌러야 완료돼요.');
    expect(plan('join', 'need', 4)?.note).toContain('09:05부터');
    expect(plan('join', 'basic', 0)?.line).toBe('기본 → 시험재단 작업 중');
    expect(plan('basic', 'need', 2)?.line).toBe('시험보조 외 1 작업 중 → 시험보조 외 1 작업 중 · 기본 시험재단');
    expect(plan('takeover', 'need', 2)).toMatchObject({ run: '담당 바꾸기', target: 15 });
    expect(plan('takeover', 'need', 6)).toMatchObject({ next: null, locked: true });
    expect(plan('takeover', 'need', 3)).toBeNull();
    expect(plan('done', 'need', 5)?.line).toBe('작업 중 → 재단 1/2 완료 · 시험재단');
    expect(plan('release', 'need', 5)?.line).toBe('시험보조 외 1 작업 중 → 시험보조 작업 중');
    expect(plan('release', 'need', 8)?.note).toBe('남은 사람이 모두 완료라 도면이 완료돼요.');
    expect(plan('undo', 'need', 9)).toMatchObject({ target: 13, line: '재단 1/2 완료 → 작업 중 · 시험재단' });
    expect(plan('undo', 'done', 10)).toBeNull();
    expect(plan('undo', 'done', 11)?.line).toBe('재단 완료 → 시험보조 외 1 작업 중');
  });

  it('반장에게 고를 일을 옛것처럼 늘어놓는다', async () => {
    const plan = await plans('board-lead');
    expect(plan('held', 'need', 2)?.choices).toEqual([
      ['remove', '시험보조 시작 취소', 'release', 15], ['give', '담당 바꾸기 ›', 'taken', 15, true], ['join', '같이 작업', 'join', null, true], ['check', '대신 완료', 'done'],
    ]);
    expect((plan('held', 'need', 6)?.choices ?? []).map(([act]) => act)).toEqual(['release', 'remove', 'takeover', 'check']);
    expect(plan('held', 'need', 7)?.note).toBe('재단 1/3 완료 — 시험반장 완료 · 시험보조 작업 중');
    expect(plan('takeover', 'need', 7)).toMatchObject({ next: 'give', run: '다음' });
    expect(plan('undo', 'done', 10)?.line).toBe('재단 완료 → 미정');
  });

  it.each(['board-english', 'board-assembler', 'crew-lead'])('%s 화면에서도 옛것과 같다', async (page) => {
    expect((await plans(page))('join', 'need', 2)?.tone).toBe('need');
  });
});

describe('카드와 이어진 일', () => {
  it('같이 작업을 저장하면 받은 사람들을 카드에 적는다', async () => {
    let view: CrewView = {};
    const look = () => { view = crew().of(cardOf('1/2')); };
    const seen = await same({ page: 'board-cutter', swap, answers: [saved('1/2', 'need', [MATE, ME])], steps: [press('1/2', 'join'), run, look] });
    expect(sentOf(seen)[0]).toEqual(['POST', '/api/production/part-marks', expect.objectContaining({ action: 'join', drawing_key: keyOf('1/2') })]);
    expect(changed(seen)).toEqual([true, true, false]);
    expect(view).toMatchObject({ n: 2, me: 'held' });
  });

  it('시작을 취소해 아무도 없으면 카드에서 사람들을 지운다', async () => {
    await same({ page: 'board-cutter', swap, answers: [saved('1/2', 'none')], steps: [press('1/2', 'join'), run] });
    expect(cardOf('1/2').hasAttribute('data-pp-crew')).toBe(false);
  });

  it('남이 먼저 시작한 도면이면 서버의 글을 말풍선으로 띄운다', async () => {
    await same({ page: 'board-cutter', swap, answers: [saved('1/3', 'need', [MATE, ME], { notice: '시험보조가 먼저 시작했어요.' })], steps: [press('1/3', 'take'), run] });
    expect(cardOf('1/3').textContent).toContain('시험보조가 먼저 시작했어요.');
  });

  it('거절되면 창에 까닭을 그대로 보인다', async () => {
    await same({ page: 'board-cutter', swap, answers: [refuse('그사이 바뀌었어요.')], steps: [press('1/2', 'join'), run] });
    expect(modalText()).toContain('그사이 바뀌었어요.');
  });

  it('도면 판이 없는 화면에서는 아무것도 내놓지 않는다', async () => {
    const before = () => { need(document, '[data-foms-parts-config]').remove(); };
    await same({ page: 'board-cutter', swap, before, steps: [click('body')] });
    expect((window as unknown as { FomsPartsCrew?: Crew }).FomsPartsCrew).toBeUndefined();
  });
});
