import { describe, expect, it, vi } from 'vitest';
import type { PartRow, PartSheet, PcSaved } from '../../../frontend/production_floor/lib/sheet-links';
import type { Answer } from './browser';
import { find } from './home-scene';
import { changed, click, key, ok, refuse, sentOf, together, wait, type Seen } from './home-screen';
import { actOf, askFor, BOX, cellOf, CLOSE, closed, doneRow, editing, editSwap, got, ONE, open, read, row, TWO } from './pc-scene';

const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const MARKS = '/api/production/part-marks';
const posts = (seen: Seen): unknown[] => sentOf(seen).filter((sent) => (sent as string[])[0] === 'POST');
const errorOf = (id: string): HTMLElement => find(`[data-key="${id}"] .fpc-sheet__err`);
const holder = (extra: object = {}): PcSaved['data'] => ({ mark: { state: 'need', holders: [{ user_id: 7, done: false, ...extra }] } });
const done = (extra: Partial<PartRow> = {}): Partial<PartSheet> => ({ rows: [doneRow(ONE, extra), row(TWO)] });

describe('완료 처리', () => {
  it('저장하고 다시 받아 바뀐 줄과 뒤에 있는 줄을 고친다', async () => {
    const kept: Element[] = [];
    const cells = '<span class="fpc-steps"><span class="fpc-s" data-foms-pc-sheet="cut" tabindex="0">재단 1/2</span></span>';
    const seen = await editing([...got(), ok({}), ...got({ ...done(), cells_html: cells, status_html: '<span class="fpc-st is-p">재단 중</span>', late: 'tight' })], [
      open, () => { kept.push(find(`[data-key="${TWO}"]`)); }, click(actOf(ONE)), click(CLOSE)]);
    expect(posts(seen)).toEqual([['POST', MARKS, { order_id: 2, drawing_key: ONE, part: 'cut', action: 'check', seen: 'need' }]]);
    expect(seen.shots[3]?.[0].html).toContain('저장하는 중…');
    expect(find(`[data-key="${TWO}"]`)).toBe(kept[1]);
    const home = find('[data-foms-home-dayrow="2"]');
    expect(home.className).toBe('fpc-r is-tight');
    expect(home.querySelector('.fpc-st')?.textContent).toBe('재단 중');
    expect(document.activeElement).toBe(find(cellOf('2', 'cut')));
    expect(sentOf(seen)).toHaveLength(5);
  });

  it('날짜 줄의 자재 칸은 그날 몫을 그대로 둔다', async () => {
    const cells = '<span class="fpc-steps"><span data-foms-mat="3">주문 전체</span></span>';
    await editing([...got({ order_id: 3 }), ok({}), ...got({ order_id: 3, cells_html: cells, late: 'late' })], [click(cellOf('3', 'cut')), click(actOf(ONE))]);
    expect(find('[data-foms-home-dayrow="3"] [data-foms-mat]').textContent).toBe('자재브론즈 유리 2');
  });

  it('공정 칸이 없는 줄은 건드리지 않고, 창은 새로 받은 차례로 그린다', async () => {
    const seen = await editing([...got(), ok({}), ...got({ rows: [row(TWO)], cells_html: '<i></i>' })], [open, () => {
      document.querySelector('[data-foms-home-dayrow="2"] .fpc-steps')?.remove();
    }, click(actOf(TWO)), click(CLOSE)]);
    expect(find('[data-foms-pc-sheet-rows]').children).toHaveLength(1);
    expect(changed(seen)[2]).toBe(true);
  });

  it.each<[string, Answer, string]>([
    ['거절하면', refuse('도면을 고치는 중이에요'), '도면을 고치는 중이에요'],
    ['까닭을 적지 않으면', [409, { success: false }], '다른 요청과 충돌했습니다. 새로고침 후 다시 시도하세요.'],
    ['답을 읽지 못하면', [502, '점검 중'], '서버 응답을 해석하지 못했습니다.'],
    ['끊기면', 'cut', OFFLINE],
  ])('%s 그 줄에 까닭을 적고, 다시 누르면 지운다', async (_name, answer, text) => {
    const seen = await editing([...got(), answer, ...got(), ok({}), ...got()], [open, click(actOf(ONE)), () => { expect(errorOf(ONE).textContent).toBe(text); }, click(actOf(ONE))]);
    expect(posts(seen)).toHaveLength(2);
    expect(errorOf(ONE).hidden).toBe(true);
  });

  it.each<[string, Answer, string]>([
    ['거절하면', refuse('안 돼요'), '안 돼요'], ['옛 꼴로 거절하면', [400, { message: '못 해요' }], '못 해요'],
    ['성공했다고 적지 않으면', [200, {}], OFFLINE], ['답을 읽지 못하면', [502, '점검 중'], OFFLINE], ['끊기면', 'cut', OFFLINE],
  ])('공용 저장 함수가 없는 화면에서 %s 그 까닭을 적는다', async (_name, answer, text) => {
    await editing([...got(), answer, ...got()], [open, click(actOf(ONE))], { noWriter: true });
    expect(errorOf(ONE).textContent).toBe(text);
  });

  it('공용 저장 함수가 없는 화면에서도 저장한다', async () => {
    const seen = await editing([...got(), ok({}), ...got(done())], [open, click(actOf(ONE))], { noWriter: true });
    expect(seen.log.find(([, url]) => url === MARKS)?.[2]).toMatchObject({ method: 'POST', credentials: 'same-origin' });
    expect(find(actOf(ONE)).textContent).toBe('완료 취소');
  });

  it('줄이 사라졌으면 까닭을 창 위에 적는다', async () => {
    await editing([...got(), refuse('빠진 도면이에요'), ...got({ rows: [] })], [open, click(actOf(ONE))]);
    expect(read('msg')).toBe('빠진 도면이에요');
    expect(document.activeElement).toBe(find(askFor('ask-no')));
  });

  it('저장하는 동안에는 두 번 눌러도 한 번만 보내고 닫지 않는다', async () => {
    const seen = await editing([...got(), ok({}), ...got()], [open, together(click(actOf(ONE)), click(actOf(ONE)), click(actOf(TWO)), click(CLOSE), key('Escape'))]);
    expect(posts(seen)).toHaveLength(1);
    expect(closed()).toBe(false);
  });

  it('답이 10초 넘게 없으면 단추를 풀고, 닫은 뒤에 온 답은 그리지 않는다', async () => {
    let answer: (value: Response) => void = () => undefined;
    const seen = await editing(got(), [open, click(actOf(ONE)), wait(9999), wait(1), click(CLOSE), () => {
      answer(new Response(JSON.stringify({ success: true, data: { order_ready: true } })));
    }], { before: (log) => {
      const others = fetch;
      vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
        if (init.method !== 'POST') return log.length > 9 ? Promise.reject(new TypeError('끊김')) : others(url, init);
        log.push(['held', url]);
        return new Promise((resolve) => { answer = resolve; });
      });
    } });
    expect(seen.shots[3]?.[1].html).toContain('is-wait');
    expect(seen.shots[4]?.[1].html).not.toContain('is-wait');
    expect(closed()).toBe(true);
    expect(find('[data-foms-pc-sheet-ask]').hidden).toBe(true);
  });

  it('저장하는 부품이 없으면 단추를 그리지 않고, 없는 줄의 단추는 아무 일도 하지 않는다', async () => {
    await editing(got(), [open], { scripts: ['sheet-parts', 'pc-sheet'], swap: { 'pc-sheet': editSwap['pc-sheet'] },
      before: () => find(BOX).setAttribute('data-edit', '0') });
    expect(document.querySelector('[data-foms-pc-sheet-rows] [data-foms-pc-sheet-act]')).toBeNull();
    const seen = await editing(got(), [open, () => { find(actOf(ONE)).setAttribute('data-key', '없음'); }, click(actOf(ONE))]);
    expect(posts(seen)).toEqual([]);
  });
});

describe('완료 취소', () => {
  const undo = { order_id: 2, drawing_key: ONE, part: 'cut', action: 'undo', seen: 'done' };

  it('이 창에서 시작까지 한 도면이면 시작도 취소한다', async () => {
    const seen = await editing([...got(done({ undo_releases: true })), ok(holder()), ok({}), ...got()], [open, click(actOf(ONE))]);
    expect(posts(seen)).toEqual([['POST', MARKS, undo], ['POST', MARKS, { ...undo, action: 'release', seen: 'need', seen_by: 7 }]]);
  });

  it.each<[string, boolean, Answer]>([
    ['오래전에 시작한 도면이면', false, ok(holder())],
    ['다시 완료돼 있으면', true, ok({ mark: { state: 'done', holders: [{ user_id: 7 }] } })],
    ['남이 작업 중이면', true, ok(holder({ user_id: 8 }))],
    ['누가 작업하는지 모르면', true, ok(holder({ user_id: null }))],
    ['둘이 작업 중이면', true, ok({ mark: { state: 'need', holders: [{ user_id: 7 }, { user_id: 8 }] } })],
    ['작업하는 사람이 없으면', true, ok({ mark: { state: 'need', holders: null } })],
    ['내 몫이 끝났으면', true, ok(holder({ done: true }))],
    ['도면 상태가 오지 않으면', true, ok(null)],
    ['거절하면', true, refuse('검수가 끝났어요')],
  ])('%s 완료만 취소한다', async (_name, releases, answer) => {
    const seen = await editing([...got(done({ undo_releases: releases })), answer, ...got()], [open, click(actOf(ONE))]);
    expect(posts(seen)).toEqual([['POST', MARKS, undo]]);
  });

  it('통째로 완료한 공정은 한 번에 취소한다', async () => {
    const seen = await editing([...got({ hand_off: true }), ok({}), ...got()], [open, click(askFor('hand-off'))]);
    expect(posts(seen)).toEqual([['POST', '/api/orders/2/production/steps', { key: 'cut', done: false }]]);
    expect(document.activeElement).toBe(find(actOf(ONE)).closest('[data-foms-pc-sheet-box]')?.querySelector(askFor('ask-no')));
  });
});

describe('제작 완료 물음', () => {
  const READY = [...got(), ok({ order_ready: true }), ...got(done())];
  const COMPLETE = ['POST', '/api/orders/2/production/complete', {}];

  it('마지막 검수까지 끝나면 묻고, 0.8초 뒤부터 누를 수 있다', async () => {
    const seen = await editing([...READY, ok({}), ...got()], [open, click(actOf(ONE)), click(askFor('ask-yes')), wait(800), click(askFor('ask-yes')), click(CLOSE)]);
    expect(posts(seen).slice(1)).toEqual([COMPLETE]);
    expect(seen.shots[2]?.[1].focus).toContain('ask-no');
    expect(read('ask-body')).toBe('시험손님대기 #2 · 도면 2장이 모두 완료됐어요. 제작 완료하면 시공 대기로 넘어가요.');
    expect(seen.shots[5]?.[1].html).toContain('제작 완료했어요 — 시공 대기로 넘어갔어요');
    expect(seen.log.some(([kind]) => kind === 'scrollIntoView')).toBe(true);
    expect(seen.log.filter(([kind]) => kind === 'reached')).toHaveLength(1); // 닫으며 누른 [다시 받기]
  });

  it('[다시 받기]가 없는 화면이면 통째로 다시 읽는다', async () => {
    const seen = await editing([...READY, ok({}), ...got()], [open, click(actOf(ONE)), wait(800), click(askFor('ask-yes')), click(CLOSE)], {
      before: () => find('[data-foms-home-reload]').remove() });
    expect(seen.log.filter(([kind]) => kind === 'reload')).toHaveLength(1);
  });

  it('거절하면 까닭을 적고 물음을 남긴다', async () => {
    const seen = await editing([...READY, refuse('보류 중이에요'), ...got()], [open, click(actOf(ONE)), wait(800), click(askFor('ask-yes'))]);
    expect(posts(seen)).toHaveLength(2);
    expect(read('msg')).toBe('보류 중이에요');
    expect(find('[data-foms-pc-sheet-ask]').hidden).toBe(false);
  });

  it('[나중에]를 누르거나 다른 칸을 열면 물음을 닫는다', async () => {
    await editing(READY, [open, click(actOf(ONE)), click(askFor('ask-no'))]);
    expect(find('[data-foms-pc-sheet-ask]').hidden).toBe(true);
    await editing([...READY, ...got()], [open, click(actOf(ONE)), click(cellOf('2', 'inspect'))]);
    expect(find('[data-foms-pc-sheet-ask]').hidden).toBe(true);
  });

  it('물을 자리가 없으면 묻지 않는다', async () => {
    await editing(READY, [open, click(actOf(ONE))], { before: () => find('[data-foms-pc-sheet-ask]').remove() });
    expect(document.activeElement).toBe(find(actOf(ONE)));
  });
});
