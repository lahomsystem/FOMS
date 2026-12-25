/** 확인 창에 적는 글이 옛것과 같은지 카드마다 견준다. */
import { describe, expect, it } from 'vitest';
import type { CrewView, Mark, ModalPlan } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { collector, offered, play, win } from './modal-scene';

const PAGES = ['board-lead', 'board-cutter', 'board-assembler', 'board-inspector', 'board-english', 'crew-lead', 'mine-cutter'];
const ACTS = ['take', 'basic', 'done', 'check', 'release', 'takeover', 'held', 'undo'];

const allCards = (): HTMLElement[] => Array.from(document.querySelectorAll<HTMLElement>('[data-pp-card]'));

interface Sheet { state: string; name?: string; mine?: boolean; at?: string; doneBy?: string; doneMine?: boolean; crew?: CrewView }

/** 화면의 첫 카드를 `sheet` 모습으로 바꾼다. */
function cardAs({ state, name = '', mine, at = '', doneBy = '', doneMine, crew }: Sheet): HTMLElement {
  const card = need(document, '[data-pp-card]');
  const values = {
    'data-state': state, 'data-picked-name': name, 'data-picked-me': mine ? '1' : '', 'data-picked-at': at,
    'data-done-name': doneBy, 'data-done-me': doneMine ? '1' : '', 'data-pp-crew': crew ? JSON.stringify(crew) : '',
  };
  Object.entries(values).forEach(([key, value]) => { card.setAttribute(key, value); });
  return card;
}

/** 옛것과 새것이 같은 값을 냈는지 보고 새것의 값을 돌려준다. */
async function both<V>(make: () => V, page = 'board-lead'): Promise<V> {
  const { step, twice } = collector(make);
  await play({ page, steps: [step] });
  const [old, now] = twice();
  expect(now).toEqual(old);
  return now as V;
}

/** 빈 class 는 보이는 것도 동작도 아니라 견주지 않는다. */
const itemOf = (card: HTMLElement, line: string, tone: string): string => win().listItem(card, line, tone).outerHTML.replace(/ class=""/g, '');

const planOf = (action: string, sheet: Sheet, page?: string): Promise<ModalPlan> => both(() => win().plan(action, cardAs(sheet)), page);

describe('화면의 카드', () => {
  it.each(PAGES)('%s 의 카드마다 옛것과 같은 글과 목록 줄을 만든다', async (page) => {
    const made = await both(() => allCards().map((card) => ({
      plans: ACTS.map((act) => win().plan(act, card)),
      note: win().ownerNote(card),
      since: win().heldSince(card),
      title: win().heldTitle(card, '시험보조'),
      first: [...ACTS, 'bulk'].map((act) => win().firstLine(act, [card])),
      item: itemOf(card, '미정 → 작업 중', 'need'),
      quiet: itemOf(card, '', 'taken'),
    })), page);
    expect(made.length).toBeGreaterThan(0);
    expect(made[0]?.plans).toHaveLength(ACTS.length);
    expect(made[0]?.item).toContain('미정 → 작업 중');
  });

  it('여러 장을 한 번에 처리하는 글에는 장수를 적는다', async () => {
    const plan = await both(() => win().bulkPlan(allCards().slice(0, 3)));
    expect(plan).toMatchObject({ title: '3장을 기본으로 할까요?', run: '3장 기본으로', tone: 'basic' });
  });

  it('그림이 깨졌거나 파일뿐인 카드도 옛것처럼 목록에 적는다', async () => {
    const [shown, broken, file, bare] = await both(() => {
      const card = cardAs({ state: 'none' });
      const item = (): string => itemOf(card, '줄', 'need');
      const thumb = need<HTMLImageElement>(card, '.pp-thumb');
      thumb.hidden = false;
      const whole = item();
      thumb.hidden = true;
      const first = item();
      thumb.outerHTML = '<span class="pp-file"><b>PDF</b></span>';
      const second = item();
      card.querySelectorAll('.pp-file, .pp-no, .pp-item, .fph-dr__nm b').forEach((node) => { node.remove(); });
      return [whole, first, second, item()];
    });
    expect(shown).toMatch(/<img[^>]*loading="eager"/);
    expect(broken).toContain('그림을 못 불러왔어요');
    expect(file).toContain('PDF');
    expect(bare).toMatch(/파일.*도면 \d+\/\d+/);
  });
});

describe('작업 중인 카드', () => {
  const at = '2026-12-15T04:10:00+00:00';

  it('내가 시작한 것과 남이 시작한 것을 옛것처럼 달리 적는다', async () => {
    const mine = await planOf('release', { state: 'need', name: '시험반장', mine: true, at });
    expect(mine).toMatchObject({ title: '재단 시작을 취소할까요?', line: '담당 시험반장 → 미정' });
    expect(mine.note).toBeUndefined();
    const other = await planOf('release', { state: 'need', name: '시험보조', at });
    expect(other).toMatchObject({ title: '시험보조 재단 시작을 취소할까요?', note: '시험보조가 12/15 13:10부터 작업 중인 도면이에요.' });
  });

  it('기본으로 처리한 사람이 있으면 옛것처럼 기본으로 돌아간다고 적는다', async () => {
    const { line } = await planOf('release', { state: 'need', name: '시험보조', crew: { basic: '시험재단' } });
    expect(line).toBe('담당 시험보조 → 기본 · 시험재단');
  });

  it('담당을 바꿀 때 맡은 사람을 알면 옛것처럼 말해 달라고 적는다', async () => {
    const known = await planOf('takeover', { state: 'need', name: '시험보조', at });
    expect(known).toMatchObject({ title: '담당을 시험보조에서 시험반장으로 바꿀까요?', run: '담당 바꾸기' });
    expect(known.note).toContain('바꾸기 전에 시험보조에게 말해 주세요.');
    const unknown = await planOf('takeover', { state: 'need' });
    expect(unknown).toMatchObject({ line: '담당 다른 사람 → 담당 시험반장', note: '' });
  });

  it('이름 끝 받침에 맞춰 옛것처럼 로나 으로를 붙인다', async () => {
    const names = ['이시영', '김보라', '박하늘', 'Kim', ''];
    expect(await both(() => names.map((name) => win().toward(name)))).toEqual(['이시영으로', '김보라로', '박하늘로', 'Kim으로', '으로']);
  });

  it('시작한 때를 넘겨받거나 모를 때도 옛것과 같다', async () => {
    const lines = await both(() => [win().heldSince(null, '이시영이', at), win().heldSince(null, '이시영이'), win().heldSince(null),
      win().heldTitle(cardAs({ state: 'need' }), '이시영')]);
    expect(lines).toEqual(['이시영이 12/15 13:10부터 작업 중인 도면이에요.', '이시영이 작업 중인 도면이에요.', '', '이시영 작업 중']);
  });
});

describe('바로 완료', () => {
  it.each([
    ['반장이 미정 카드를 시작할 때만', 'board-lead', 'none', true],
    ['이미 시작한 카드에는', 'board-lead', 'need', false],
    ['제 파트만 보는 직원에게는', 'board-cutter', 'none', false],
  ])('%s 옛것과 같이 정한다', async (_name, page, state, direct) => {
    expect((await planOf('take', { state }, page)).direct).toBe(direct);
  });
});

describe('누구 것인지 알리는 줄', () => {
  it.each<[string, Sheet, string]>([
    ['남이 작업 중', { state: 'need', name: '시험보조' }, '시험보조가 작업 중인 도면이에요'],
    ['내가 작업 중', { state: 'need', name: '시험반장', mine: true }, ''],
    ['여럿이 작업 중', { state: 'need', name: '시험보조', crew: { who_subj: '시험보조 외 2명이' } }, '시험보조 외 2명이 작업 중인 도면이에요'],
    ['남이 완료', { state: 'done', doneBy: '시험재단' }, '시험재단이 완료한 도면이에요'],
    ['여럿이 완료', { state: 'done', doneBy: '시험재단', crew: { done_subj: '시험재단 외 1명이' } }, '시험재단 외 1명이 완료한 도면이에요'],
    ['내가 완료', { state: 'done', doneBy: '시험반장', doneMine: true }, ''],
    ['누가 했는지 모르는 완료', { state: 'done' }, ''],
    ['남이 기본으로 처리', { state: 'basic', doneBy: '시험재단', crew: { done_subj: '쓰지 않는 글' } }, '시험재단이 기본으로 한 도면이에요'],
    ['미정', { state: 'none' }, ''],
  ])('%s인 카드', async (_name, sheet, text) => {
    expect(await both(() => win().ownerNote(cardAs(sheet)))).toBe(text);
  });

  it('반장이 아니면 옛것처럼 적지 않는다', async () => {
    expect(await both(() => win().ownerNote(cardAs({ state: 'need', name: '시험보조' })), 'board-cutter')).toBe('');
  });
});

it('거절됐을 때의 지금 모습을 옛것처럼 적는다', async () => {
  const marks: (Mark | undefined)[] = [
    undefined, { state: 'need', crew: { who: '이시영 · 김재단' } }, { state: 'need', picked_by_name: '이시영' }, { state: 'need' },
    { state: 'done', crew: { done: '이시영 외 1' }, done_by_name: '김재단' }, { state: 'done', done_by_name: '김재단' }, { state: 'done' },
    { state: 'basic', crew: { done: '쓰지 않는 글' }, done_by_name: '김재단' }, { state: 'basic' }, { state: 'none' },
  ];
  expect(await both(() => marks.map((mark) => win().nowLine(mark)))).toEqual([
    '', '지금: 이시영 · 김재단 작업 중', '지금: 이시영 작업 중', '지금: 다른 사람 작업 중',
    '지금: 재단 완료 · 이시영 외 1', '지금: 재단 완료 · 김재단', '지금: 재단 완료',
    '지금: 기본 · 김재단', '지금: 기본', '지금: 담당 미정',
  ]);
});

it('확인 창이 없는 읽기 전용 화면에서는 옛것처럼 시작하지 않는다', async () => {
  expect(await both(offered, 'board-viewer')).toBe(false);
});
