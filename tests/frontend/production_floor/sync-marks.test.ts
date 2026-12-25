import { describe, expect, it } from 'vitest';
import { cardOf, close, mark, MATE, ME, modalHidden, press } from './board-parts-scene';
import { mine } from './finish-scene';
import { changed, ok, wait } from './home-screen';
import { asked, floor, LATER, line, sinces, synced } from './sync-scene';

const FIRST = '2026-12-16T04:59:45.000000';
const tick = wait(30000);
const cut = (spot: string, state: string, more: Record<string, unknown> = {}): Record<string, unknown> => line('cut', spot, state, more);
const other = (spot: string, part: string): string => cardOf(spot).querySelector(`[data-pp-other="${part}"]`)?.outerHTML ?? '';
const hold = { kind: 'hold', text: '보류', why: '보류한 주문이에요.', code: 'HOLD_ACTIVE' };
const drawing = { kind: 'draw', text: '도면 고치는 중', why: '도면을 고치고 있어요.', code: 'DRAWING_REVISING' };

describe('이 파트의 표시', () => {
  it('바뀐 카드만 고치고 이미 같은 카드는 그대로 둔다', async () => {
    const row: Record<string, unknown> = { part: 'cut', ...mark('2/1', 'need', [MATE]) };
    const seen = await floor('board-lead', [synced([row]), synced([row]), synced([{ ...row, crew: { ...row.crew as object, sig: '15:1' } }])], [tick, tick, tick]);
    expect(changed(seen)).toEqual([true, false, true]);
    expect(cardOf('2/1').dataset.state).toBe('need');
  });

  it('표시가 지워지면 아직 정하지 않은 카드로 되돌린다', async () => {
    const seen = await floor('board-lead', [synced([cut('2/1', 'done', { done_by_name: '이영희' })]), synced([cut('2/1', '')])], [tick, tick]);
    expect(changed(seen)).toEqual([true, true]);
    expect(cardOf('2/1').dataset.state).toBe('none');
  });

  it('확인 창에 걸린 카드는 건너뛰고 다음에 같은 때부터 다시 받는다', async () => {
    const answers = [synced([cut('2/1', 'need', { picked_by_name: '김철수' })], { blocks: { 2: { all: hold } } }), synced([cut('2/1', 'need', { picked_by_name: '김철수' })])];
    const open: boolean[] = [];
    const seen = await floor('board-lead', answers, [
      press('2/1', 'basic'), () => { open.push(!modalHidden()); }, tick, () => { open.push(cardOf('2/1').dataset.pickedName === ''); }, close, tick,
    ]);
    expect(open).toEqual([true, true, true, true]);
    expect(sinces(seen)).toEqual([FIRST, FIRST]);
    expect(cardOf('2/2').dataset.ppBlock).toBe('hold');
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
  });

  it('화면에 카드가 없는 도면이 내 것이 되면 화면을 다시 받는다', async () => {
    const seen = await floor('mine-cutter', [synced([{ part: 'cut', ...mark('1/1', 'need', [ME]) }]), 'cut'], [tick, wait(1000)]);
    expect(seen.log.filter(([kind]) => kind === 'fetch').length).toBeGreaterThan(1);
  });

  it('도면 카드 부품이 없으면 아무것도 고치지 않고 같은 때부터 다시 받는다', async () => {
    const swap = { 'parts-sync': async () => { (await import('../../../frontend/production_floor/board/sync')).startSync(); } };
    const row = synced([cut('2/1', 'need')], { blocks: { 2: { all: hold } }, finish: { 2: null } });
    const seen = await floor('board-lead', [row, synced([])], [tick, tick], { swap, scripts: ['lang', 'home', 'parts-sync'] });
    expect(sinces(seen)).toEqual([FIRST, FIRST]);
    expect(changed(seen)).toEqual([false, false]);
  });
});

describe('다른 파트의 표시', () => {
  it('카드에 적힌 그 파트의 글과 색만 바꾼다', async () => {
    const row = line('assemble', '2/1', 'done', { word: '완료', tone: 'done' });
    const seen = await floor('board-lead', [synced([row]), synced([row])], [tick, tick]);
    expect(changed(seen)).toEqual([true, false]);
    expect(other('2/1', 'assemble')).toBe('<span class="fph-by pp-w-done" data-pp-other="assemble"><i>조립</i> 완료</span>');
    expect(cardOf('2/1').dataset.state).toBe('none');
  });

  it('색이 없거나 카드에 없는 파트면 그대로 두고, 글이 없으면 비운다', async () => {
    const seen = await floor('board-lead', [
      synced([line('assemble', '2/1', 'done', { word: '완료' }), line('paint', '2/1', 'done', { word: '완료', tone: 'done' })]),
      synced([line('assemble', '2/1', 'done', { tone: 'done' })]),
    ], [() => { cardOf('2/1').querySelector('[data-pp-other="assemble"] i')?.remove(); }, tick, tick]);
    expect(changed(seen)).toEqual([true, false, true]);
    expect(other('2/1', 'assemble')).toBe('<span class="fph-by pp-w-done" data-pp-other="assemble"> </span>');
  });

  it('앞 파트가 모두 끝나면 검수 카드가 열린다', async () => {
    const done = { word: '완료', tone: 'done' };
    const seen = await floor('board-inspector', [synced([line('cut', '2/1', 'done', done)]), synced([line('assemble', '2/1', 'done', done)])], [tick, tick]);
    expect(changed(seen)).toEqual([true, true]);
    expect(cardOf('2/1').querySelector('[aria-disabled="true"]')).toBeNull();
    expect(seen.log.some(([kind, name]) => kind === 'event' && name === 'foms:part-card-updated')).toBe(true);
  });
});

describe('다른 공장 카드', () => {
  /** 이 공장이 만들지 않는 장. 누를 수 없고 글만 보인다. */
  const away = (part = 'cut'): void => {
    const card = document.createElement('article');
    card.className = 'pp-card is-elsewhere';
    for (const [name, value] of Object.entries({ 'pp-elsewhere': '', 'order-id': '77', key: 'orders/77/drawing/1.png', part })) card.setAttribute(`data-${name}`, value);
    card.innerHTML = '<span class="fph-by pp-w-none" data-pp-other="assemble"><i>조립</i> 미정</span><button type="button"><span data-pp-elsewhere-text>처음</span></button>';
    cardOf('2/1').after(card);
  };
  const text = (): string => document.querySelector('[data-pp-elsewhere-text]')?.textContent ?? '';
  const people = (crew: object, more: object = {}): Record<string, unknown> => ({ crew, ...more });

  it.each([
    ['need', people({ who: '홍길동 · 김철수' }), '홍길동 · 김철수 작업 중'],
    ['need', people({}, { picked_by_name: '홍길동' }), '홍길동 작업 중'],
    ['need', { crew: null }, '작업 중'],
    ['done', people({ done: '이영희' }, { done_by_name: '홍길동' }), '재단 완료 · 이영희'],
    ['done', { crew: null, done_by_name: '홍길동' }, '재단 완료 · 홍길동'],
    ['done', people({}), '재단 완료'],
    ['basic', people({ done: '이영희' }, { done_by_name: '홍길동' }), '기본 · 홍길동'],
    ['basic', people({}), '기본'],
    ['none', people({ who: '홍길동' }), '미정'],
  ])('%s 표시면 글을 서버가 그리는 것과 같게 적는다', async (state, more, want) => {
    const seen = await floor('board-lead', [synced([cut('77/1', state, more), cut('77/2', 'need')])], [tick], { before: () => { away(); } });
    expect(asked(seen)[0]?.searchParams.get('order_ids')).toContain('77');
    expect(text()).toBe(want);
  });

  it('다른 파트의 표시는 그 파트 칸에만 적는다', async () => {
    await floor('board-lead', [synced([line('assemble', '77/1', 'need', { word: '작업 중', tone: 'need' })])], [tick], { before: () => { away(); } });
    expect(text()).toBe('처음');
    expect(document.querySelector('[data-pp-elsewhere] .pp-w-need')?.textContent).toBe('조립 작업 중');
  });
});

describe('막힌 주문', () => {
  it('그 도면만 막힌 까닭을 주문의 까닭보다 먼저 적고, 풀리면 단추를 되돌린다', async () => {
    const seen = await floor('board-lead', [
      synced([], { blocks: { 2: { keys: { 'orders/2/drawing/1.png': drawing }, all: hold }, 3: null } }), synced([], { blocks: { 2: {} } }),
    ], [tick, () => [cardOf('2/1'), cardOf('2/2')].map((card) => card.dataset.ppBlock), tick]);
    expect(seen.shots[1]?.[1].html).toContain('도면 고치는 중');
    expect(seen.shots[1]?.[1].html).toContain('data-pp-block="hold"');
    expect(sinces(seen)).toEqual([FIRST, LATER]);
    expect(cardOf('2/1').dataset.ppBlock ?? '').toBe('');
  });
});

describe('검수 카드의 [제작 완료]', () => {
  const offer = { factory: null, date: '2026-12-17', sheets: 2, run: '제작 완료' };
  const button = (): Element | null => cardOf('2/1').querySelector('[data-pp-act="finish"]');
  const done = { part: 'inspect', ...mark('2/1', 'done', [], { done_by_name: '시험검수', done_by_user_id: 16 }) };

  it('서버가 주면 넣고, 비우면 뺀다', async () => {
    const had: boolean[] = [];
    await floor('board-inspector', [synced([done], { finish: { 2: offer } }), synced([], { finish: { 2: null } })], [
      tick, () => { had.push(button() !== null); }, tick, () => { had.push(button() !== null); },
    ]);
    expect(had).toEqual([true, false, true, false]);
  });

  it('확인 창에 걸린 카드가 있는 주문은 다음에 다시 받는다', async () => {
    const seen = await floor('board-inspector', [ok({ photos: [] }), synced([], { finish: { 2: offer } }), synced([])], [
      mine('2/1'), press('2/1', 'done'), wait(1000), wait(29000), tick,
    ]);
    expect(modalHidden()).toBe(false);
    expect(sinces(seen)).toEqual([FIRST, FIRST]);
    expect(button()).toBeNull();
  });
});
