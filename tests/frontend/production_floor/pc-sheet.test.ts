import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Answer } from './browser';
import { find } from './home-scene';
import { changed, click, fire, key, ok, refuse, same, sentOf, together, type Step } from './home-screen';
import {
  actOf, BOX, cellOf, CLOSE, closed, doneRow, editing, editSwap, got, ONE, open, read, reading, row, sheetOf, startSheet, TWO,
} from './pc-scene';

const ROWS = '[data-foms-pc-sheet-rows]';
const rowsText = (): string[] => Array.from(find(ROWS).children, (node) => node.textContent ?? '');
const focused = (): Element | null => document.activeElement;

describe('창 열기', () => {
  it('공정 칸을 누르면 도면 목록과 바뀐 기록을 받아 그린다', async () => {
    const seen = await reading(got(), [open]);
    expect(sentOf(seen)).toEqual([
      ['GET', '/api/production/part-sheet?order_id=2&part=cut', null], ['GET', '/api/production/part-history?order_id=2&part=cut', null]]);
    expect(seen.shots[1]?.[0].html).toContain('불러오는 중…');
    expect(read('title')).toBe('재단 · 도면 2장');
    expect(read('sub')).toBe('시험손님대기 #2');
    expect(find(ROWS).children).toHaveLength(2);
    expect(find('[data-foms-pc-sheet-log]').children.length).toBeGreaterThan(0);
    expect(document.querySelector(`${ROWS} [data-foms-pc-sheet-act]`)).toBeNull();
    expect(focused()).toBe(find(CLOSE));
  });

  it('줄마다 색 · 공장 · 한 일 · 넘김 · 막힘을 서버 글 그대로 적는다', async () => {
    await editing(got({ notice: '도면을 고치는 중이에요', start_note: '첫 도면을 완료하면 제작을 시작해요', fix: { note: '고침' }, rows: [
      doneRow(ONE, { color: { segs: [{ text: '흰색' }, { text: '먹색', rare: true }] }, factory: 2, factory_label: '2공장', handed: '김철수 → 홍길동' }),
      row(TWO, { color: { segs: [] }, factory: 1, factory_label: '1공장', act: null, block: { kind: 'hold', text: '보류 중이에요', why: '치수 확인' } }),
      row('orders/2/drawing/3', { filename: '', view_url: '', block: { kind: 'order', text: '재단이 먼저예요' } }),
    ] }), [click(cellOf('2', 'assemble'))]);
    const [first, second, third] = rowsText();
    expect(first).toContain('흰색 · 먹색도면 1/2붙박이장2공장시작 홍길동 · 11/25 08:10완료 홍길동 · 11/25 11:30김철수 → 홍길동');
    expect(first).toContain('완료 취소');
    expect(second).toContain('PDF색은 도면에서 확인해 주세요');
    expect(second).not.toContain('완료 처리');
    expect(find('.fpc-sheet__blk.is-hold').title).toBe('치수 확인');
    expect(third).toContain('완료 처리');
    expect(read('note')).toBe('도면을 고치는 중이에요');
    expect(find('[data-foms-pc-sheet-start]').hidden).toBe(false);
  });

  it('그림을 못 받으면 그 자리에 글을 적는다', async () => {
    await reading(got(), [open, fire(() => find(`${ROWS} img`), () => new Event('error'))]);
    expect(find('.fpc-sheet__broken').textContent).toBe('그림을 못 불러왔어요');
  });

  it('Enter 와 Space 로도 열고 다른 글쇠는 그대로 둔다', async () => {
    const seen = await reading([...got(), ...got()], [
      key('a', cellOf('2', 'cut')), key('Enter', cellOf('2', 'cut')), click(CLOSE), key(' ', cellOf('2', 'inspect'))]);
    expect(sentOf(seen)).toHaveLength(4);
    expect(seen.log.filter(([kind]) => kind === 'reached')).toEqual([
      ['reached', 'keydown', false], ['reached', 'keydown', true], ['reached', 'keydown', true]]);
  });

  it('작업 시트에서는 그 주문의 도면을 연다', async () => {
    const seen = await same({ page: 'sheet-pc-7', swap: { 'pc-sheet': startSheet }, answers: got({ order_id: 7 }), steps: [
      click('[data-foms-pc-sheet="cut"]'), click(CLOSE)] });
    expect(sentOf(seen)[0]).toEqual(['GET', '/api/production/part-sheet?order_id=7&part=cut', null]);
    expect(focused()).toBe(find('[data-foms-pc-sheet="cut"]'));
  });

  it('창이 없는 화면에서는 아무것도 하지 않는다', async () => {
    const seen = await reading([], [open], { before: () => find(BOX).remove() });
    expect(changed(seen)).toEqual([false]);
    expect(seen.log).toEqual([['reached', 'click', false]]);
  });

  it('생산 화면이 아니면 아무것도 하지 않는다', async () => {
    const seen = await reading([], [], { scripts: ['pc-sheet'], before: () => { document.body.innerHTML = '<p>다른 화면</p>'; } });
    expect(seen.log).toEqual([]);
  });
});

describe('받지 못했을 때', () => {
  const NOTHING: Answer = [200, { success: true, data: null }];
  it.each<[string, Answer, string]>([
    ['끊기면', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
    ['거절하면', refuse('볼 수 없는 주문이에요', 403), '볼 수 없는 주문이에요'],
    ['까닭이 없으면', [500, { success: false }], '불러오지 못했어요. 다시 눌러 주세요.'],
    ['답을 읽지 못하면', [502, '점검 중'], '불러오지 못했어요. 다시 눌러 주세요.'],
    ['자료가 비었으면', NOTHING, '불러오지 못했어요. 다시 눌러 주세요.'],
  ])('목록이 %s 그 까닭을 적는다', async (_name, answer, text) => {
    await reading([answer, ok({ items: [] })], [open]);
    expect(read('msg')).toBe(text);
    expect(find(ROWS).children).toHaveLength(0);
  });

  it.each<[string, Answer, string]>([
    ['끊기면', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
    ['거절하면', refuse('안 돼요', 403), '기록을 못 불러왔어요. 다시 눌러 주세요.'],
  ])('기록만 %s 목록은 그리고 기록 자리에 적는다', async (_name, answer, text) => {
    await reading([ok(sheetOf({ keys: undefined, cancel_keys: undefined })), answer], [open]);
    expect(find(ROWS).children).toHaveLength(2);
    expect(read('log')).toBe(text);
  });

  it('기록을 그리는 부품이 없으면 기록 칸을 숨긴다', async () => {
    await reading(got(), [open], { scripts: ['pc-sheet'] });
    expect(find('[data-foms-pc-sheet-log]').hidden).toBe(true);
    expect(find(ROWS).children).toHaveLength(2);
  });

  it('다른 칸을 열거나 닫은 뒤에 온 답은 버린다', async () => {
    const seen = await reading([...got(), ...got({ label: '조립', part: 'assemble' })], [together(open, click(cellOf('2', 'assemble')))]);
    expect(sentOf(seen)).toHaveLength(4);
    expect(read('title')).toBe('조립 · 도면 2장');
    await reading(got(), [together(open, click(CLOSE))]);
    expect(closed()).toBe(true);
    expect(find(ROWS).children).toHaveLength(0);
  });
});

describe('닫기와 자판', () => {
  const press = (name: string, shiftKey = false): Step => fire(() => document.activeElement ?? document.body,
    () => new KeyboardEvent('keydown', { key: name, shiftKey, bubbles: true, cancelable: true }));
  /** 흉내 낸 브라우저는 칸이 보이는지 모른다. */
  const unseen = (): void => { Object.defineProperty(HTMLElement.prototype, 'offsetParent', { value: null, configurable: true }); };
  afterEach(() => { Reflect.deleteProperty(HTMLElement.prototype, 'offsetParent'); });

  it('바깥이나 Esc 로 닫으면 누른 칸으로 초점이 돌아간다', async () => {
    await reading(got(), [open, click('.foms-reason-sheet__backdrop[data-foms-pc-sheet-close]')]);
    expect(closed()).toBe(true);
    expect(focused()).toBe(find(cellOf('2', 'cut')));
    await reading(got(), [press('Escape'), open, press('Escape')]);
    expect(closed()).toBe(true);
  });

  it('창 안의 빈 곳을 눌러도 닫히지 않고 밖으로도 알리지 않는다', async () => {
    const seen = await reading(got(), [open, click(ROWS), click('.fph-pane__h')]);
    expect(closed()).toBe(false);
    expect(seen.log.filter(([kind]) => kind === 'reached')).toHaveLength(1);
  });

  it('Tab 은 창 안에서만 돈다', async () => {
    const stops: (string | null)[] = [];
    const note: Step = () => { stops.push(focused()?.className ?? null); };
    await reading(got(), [open, press('Tab', true), note, press('Tab'), note, press('Tab'), note, press('Tab', true), note, press('a'), note,
      () => { (focused() as HTMLElement).blur(); }, press('Tab'), note, () => { (focused() as HTMLElement).blur(); }, press('Tab', true), note]);
    const [x, first, last] = ['foms-prod-home__btn fpc-sheet__x', 'fpc-sheet__pic', 'fpc-sheet__pic is-file'];
    expect(stops.slice(7)).toEqual([last, x, first, x, x, x, last]);
  });

  it('보이는 칸이 없으면 Tab 을 브라우저에 맡긴다', async () => {
    const seen = await reading(got(), [open, press('Tab')], { before: unseen });
    expect(seen.log[seen.log.length - 1]).toEqual(['reached', 'keydown', false]);
  });

  it('확인 창이 위에 떠 있으면 Esc 는 그 창이 받는다', async () => {
    await editing(got(), [open, () => { find('[data-foms-sheet-confirm]').hidden = false; }, press('Escape')]);
    expect(closed()).toBe(false);
  });

  it('화면이 바뀌면 문서에 단 자판 듣기를 뗀다', async () => {
    const off = vi.spyOn(document, 'removeEventListener');
    const seen = await reading(got(), [open, () => {
      find('[data-foms-prod-home]').remove();
      document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
    }, key('Escape')], { scripts: ['sheet-parts', 'pc-sheet'] });
    expect(seen.log[seen.log.length - 1]).toEqual(['reached', 'keydown', false]);
    expect(off).toHaveBeenCalledWith('keydown', expect.any(Function), true);
  });
});

describe('바로 열기', () => {
  const asked = (part = 'cut') => (): void => {
    find(BOX).setAttribute('data-foms-pc-sheet-open', part);
    find('[data-foms-home-dayrow="2"]').classList.add('is-focus');
  };
  const pages = (log: unknown[][]): unknown[][] => log.filter(([kind, state]) => kind === 'replaceState' && JSON.stringify(state).includes('fomsPcOpen'));

  it('남은 공정에서 왔으면 그 공정을 열고 기록에 남긴다', async () => {
    const seen = await editing(got(), [], { before: asked() });
    expect(pages(seen.log)).toEqual([['replaceState', { fomsPcOpen: 1 }, undefined]]);
    expect(read('title')).toBe('재단 · 도면 2장');
    expect(document.querySelectorAll(`${ROWS} [data-foms-pc-sheet-act]`)).toHaveLength(2);
  });

  it('이미 연 적이 있거나 그 공정 칸이 없으면 열지 않는다', async () => {
    const stateSpy = (): void => { asked()(); vi.spyOn(window.history, 'state', 'get').mockReturnValue({ fomsPcOpen: 1 }); };
    await editing([], [], { before: stateSpy });
    expect(closed()).toBe(true);
    await editing([], [], { before: asked('edge') });
    expect(closed()).toBe(true);
    await editing([], [], { before: () => find(BOX).setAttribute('data-foms-pc-sheet-open', 'cut') });
    expect(closed()).toBe(true);
  });

  it('기록에 남기지 못해도 연다', async () => {
    await editing(got(), [], { scripts: ['sheet-parts', 'pc-sheet', 'pc-sheet-write'], before: () => {
      asked()();
      vi.spyOn(window.history, 'replaceState').mockImplementation(() => { throw new Error('막힘'); });
    } });
    expect(closed()).toBe(false);
  });

  it('저장하는 부품을 먼저 시작해도 같다', async () => {
    await editing(got(), [], { before: asked(), swap: { ...editSwap, 'pc-sheet': async () => {
      const { startPcSheetWrite } = await import('../../../frontend/production_floor/pc/write');
      startPcSheetWrite();
      await startSheet();
    } } });
    expect(find(actOf(ONE)).textContent).toBe('완료 처리');
  });
});
