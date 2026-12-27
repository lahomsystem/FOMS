import { describe, expect, it } from 'vitest';
import { find, setOnline, textOf } from './home-scene';
import { changed, click, ok, refuse, sentOf, together } from './home-screen';
import { cells, COMPLETE, NET, sheet, STATUS, step, useCells } from './sheet-page-scene';

const steps = (done: string[], more: object = {}): object => ({
  steps: ['cut', 'edge', 'assemble', 'inspect'].map((key) => ({ key, done: done.includes(key), by_name: done.includes(key) ? ' 홍길동 ' : null, at: done.includes(key) ? '2026-12-16T09:05:00+09:00' : null })),
  ...more,
});
const note = (key: string): string => textOf(`${step(key)} small`);
const isGray = (): boolean => find(COMPLETE).getAttribute('aria-disabled') === 'true';

describe('공정 칸을 누를 때', () => {
  it('완료를 저장하고 누가 언제 했는지와 지금 할 공정을 적는다', async () => {
    const seen = await cells([ok(steps(['cut'], { complete_ready: false }))], [click(`${step('cut')} span`)]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/16/production/steps', { key: 'cut', done: true }]]);
    expect(note('cut')).toMatch(/^홍길동 · 12\/1[56] \d\d:05$/);
    expect(note('edge')).toBe('지금 여기');
    expect(find(step('edge')).classList.contains('is-now')).toBe(true);
    expect(textOf('[data-foms-sheet-steps-count]')).toBe('1/4');
    expect(textOf(STATUS)).toMatch(/^저장됨 \d\d:00$/);
    expect(isGray()).toBe(true);
  });

  it('완료한 칸을 누르면 완료를 취소하고, 모두 완료하면 제작 완료를 켠다', async () => {
    const seen = await cells([ok(steps(['cut', 'edge', 'assemble'])), ok(steps(['cut', 'edge', 'assemble', 'inspect'], { complete_ready: true }))],
      [click(step('inspect')), click(step('inspect'))], ['cut', 'edge', 'assemble', 'inspect']);
    expect(sentOf(seen)).toEqual([false, true].map((done) => ['POST', '/api/orders/16/production/steps', { key: 'inspect', done }]));
    expect(changed(seen)).toEqual([true, true]);
    expect(isGray()).toBe(false);
    expect(find(COMPLETE).className).toContain('--pri');
  });

  it('서버가 공정을 돌려주지 않으면 누른 칸만 바꾸고 칸을 보고 제작 완료를 켠다', async () => {
    await cells([ok({}), [200, { success: true }], ok({ steps: [] })], [click(step('cut')), click(step('edge')), click(step('cut'))]);
    expect(['cut', 'edge'].map((key) => find(step(key)).getAttribute('aria-pressed'))).toEqual(['false', 'true']);
    expect(isGray()).toBe(true);
    // 한 칸도 체크하지 않은 주문은 누를 수 있다.
    await cells([ok({})], [click(step('cut'))], ['cut']);
    expect(isGray()).toBe(false);
  });

  it('화면에 없는 공정은 건너뛰고, 읽을 수 없는 시각은 적지 않는다', async () => {
    const odd = { steps: [{ key: 'pack', done: false }, { key: 'cut', done: true, at: '모름' }, { key: 'edge', done: false }] };
    await cells([ok(odd)], [click(step('cut'))]);
    expect([note('cut'), note('edge')]).toEqual(['', '지금 여기']);
    expect(textOf('[data-foms-sheet-steps-count]')).toBe('1/3');
  });

  it('저장하는 동안 또 눌러도 한 번만 보낸다', async () => {
    const seen = await cells([ok(steps(['cut']))], [together(click(step('cut')), click(step('cut')))]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(seen.shots[1]?.[0].html).toContain('저장하는 중…');
  });

  it('거절한 까닭을 적고, 도면마다 완료하는 공정이면 칸 아래에 적는다', async () => {
    const perSheet = { success: false, error: '도면에서 완료해 주세요.', data: { code: 'STEP_PER_SHEET' } };
    await cells([refuse('권한이 없어요', 403)], [click(step('cut'))]);
    expect(textOf(STATUS)).toBe('권한이 없어요');
    expect(find(STATUS).classList.contains('is-bad')).toBe(true);
    await cells([[409, perSheet]], [click(step('cut'))]);
    expect([textOf(STATUS), textOf('[data-foms-sheet-stepmsg]')]).toEqual(['', '도면에서 완료해 주세요.']);
  });

  it('끊기면 연결 끊김으로 바꾸고, 다시 저장되면 되돌린다', async () => {
    await cells(['cut'], [click(step('cut'))]);
    expect([textOf(NET), textOf(STATUS)]).toEqual(['연결 끊김', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.']);
    await cells(['cut', refuse()], [click(step('cut')), click(step('cut'))]);
    expect(textOf(NET)).toBe('연결 좋음');
  });

  it.each([['답을 읽지 못했을 때', [502, '<h1>점검</h1>'], '서버 응답을 읽지 못했어요.'], ['까닭 없이 거절했을 때', [500, { success: false }], '처리하지 못했어요'],
    ['먼저 바뀌었을 때', [409, { success: false }], '다른 사람이 먼저 바꿨어요. [다시 받기]를 눌러 주세요.'], ['끊겼을 때', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.']] as const)(
    '공용 저장 함수가 없는 화면에서도 %s 까닭을 적는다', async (_when, answer, text) => {
      await cells([answer as never], [click(step('cut'))], [], { noWriter: true });
      expect(textOf(STATUS)).toBe(text);
    },
  );

  it('잠긴 칸은 보내지 않고 까닭만 적는다', async () => {
    const seen = await cells([], [click(step('cut'))], [], { before: () => useCells([], true) });
    expect(textOf(STATUS)).toBe('공정은 도면에서 작업해요');
    expect(sentOf(seen)).toEqual([]);
    const locked = (): void => {
      useCells([], true);
      find('.foms-prod-page__steps').insertAdjacentHTML('afterend', '<p data-foms-sheet-steps-locked> 반장만 체크해요 </p>');
    };
    await cells([], [click(step('cut'))], [], { before: locked });
    expect(textOf(STATUS)).toBe('반장만 체크해요');
  });

  it('도면이 있는 주문은 묻는 부품이 멈추면 보내지 않는다', async () => {
    const keepParts = (): void => {
      const parts = find('[data-foms-sheet-parts]').getAttribute('data-foms-sheet-parts') ?? '';
      useCells();
      find('section[aria-label="공정"]').setAttribute('data-foms-sheet-parts', parts);
    };
    const seen = await sheet('sheet-lead-17', [], [click(step('cut'))], { before: keepParts });
    expect(sentOf(seen)).toEqual([]);
    expect(textOf('[data-foms-sheet-stepmsg]')).toBe('도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요.');
  });

  it('서버가 적은 글이 있는 칸은 글을 두고, 완료를 취소하면 보기 줄로 바뀐다', async () => {
    const seen = await sheet('sheet-lead-17', [ok(steps(['assemble', 'inspect'], { parts: { cut: { done: false } } }))], [click(step('cut'))]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/17/production/steps', { key: 'cut', done: false }]]);
    expect(document.querySelector(step('cut'))).toBeNull();
    expect(note('assemble')).toContain('작업 시트에서 완료');
    expect(textOf('[data-foms-sheet-steps-count]')).toBe('2/4');
  });

  it('공정 부품이 없는 화면에서도 저장한다', async () => {
    const seen = await cells([ok(steps(['cut'])), refuse('못 해요')], [click(step('cut')), click(step('edge'))], [], { scripts: ['sheet-page'] });
    expect(sentOf(seen)).toHaveLength(2);
    expect(textOf(STATUS)).toBe('못 해요');
  });
});

describe('회색 [제작 완료]를 누를 때', () => {
  const gray = (done: string[]) => (): void => { useCells(done); find(COMPLETE).setAttribute('aria-disabled', 'true'); };
  const reached = (seen: { log: unknown[][] }): number => seen.log.filter(([kind]) => kind === 'reached').length;

  it('남은 공정을 적고, 저장하는 스크립트까지 가지 않는다', async () => {
    const seen = await cells([], [click(COMPLETE)], [], { before: gray(['cut']) });
    expect(textOf(STATUS)).toBe('공정 4칸(재단 · 엣지 · 조립 · 검수)을 모두 끝내야 제작 완료를 누를 수 있어요. 남은 공정: 엣지 · 조립 · 검수');
    expect(reached(seen)).toBe(0);
    await cells([], [click(COMPLETE)], [], { before: gray(['cut', 'edge', 'assemble', 'inspect']) });
    expect(textOf(STATUS)).toBe('공정 4칸(재단 · 엣지 · 조립 · 검수)을 모두 끝내야 제작 완료를 누를 수 있어요.');
  });

  it('도면마다 완료하는 주문은 남은 장수를 적는다', async () => {
    const seen = await sheet('sheet-lead-1', [], [click(COMPLETE)]);
    expect(textOf(STATUS)).toContain('미완료가 있어요 — 재단 2장');
    expect(reached(seen)).toBe(0);
  });

  it('파란 단추는 그대로 지나간다', async () => {
    expect(reached(await sheet('sheet-lead-16', [], [click(COMPLETE)]))).toBe(1);
  });

  it('인터넷이 끊긴 채 열면 연결 끊김으로 시작한다', async () => {
    await cells([], [], [], { before: () => { useCells(); setOnline(false); } });
    expect(textOf(NET)).toBe('연결 끊김');
  });
});
