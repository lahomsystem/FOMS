import { describe, expect, it } from 'vitest';
import { changed, click, key, ok, refuse, type Seen, sentOf, type Step, together, wait } from './home-screen';
import { callParts, find, page, part, partData, parts, plant, said, say, textOf } from './sheet-parts-scene';

const BOX = '[data-foms-sheet-confirm]';
const YES = '[data-foms-sheet-confirm-yes]';
const NO = '[data-foms-sheet-confirm-no]';
const MESSAGE = '[data-foms-sheet-stepmsg]';
const STATUS = '[data-foms-sheet-status]';
const step = (name: string): string => `[data-foms-sheet-step="${name}"]`;
const UNDO = '[data-tablet-sheet-action="production-uncomplete"]';
const COMPLETE = '[data-tablet-sheet-action="production-complete"]';
const PER_SHEET = '도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요.';
const saveOf = (name: string, done: boolean): unknown[] => ['POST', '/api/orders/17/production/steps', { key: name, done }];
/** 창을 연 누름의 둘째 누름으로 치지 않을 만큼 기다린다. */
const GUARD = wait(400);

describe('확인 창', () => {
  it('바로 뒤의 누름은 버리고, 그 뒤의 누름만 저장한다', async () => {
    const seen = await parts('sheet-lead-17', [ok({})], [click(UNDO), click(YES), wait(399), click(YES), wait(1), click(YES), click(YES)]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/17/production/uncomplete', {}]]);
    expect(changed(seen).slice(0, 4)).toEqual([true, false, false, false]);
    expect(find(BOX).hidden).toBe(true);
  });

  it('닫기 · 바탕 · Esc 로 닫으면 초점이 누른 단추로 돌아간다', async () => {
    for (const close of [click(NO, 1), click(NO, 0), key('Escape')]) {
      const seen = await parts('sheet-lead-17', [], [click(UNDO), GUARD, close, key('Escape'), key('Tab')]);
      expect(seen.shots[1]?.[1].focus).toContain('data-foms-sheet-confirm-no');
      expect(seen.shots[3]?.[1].focus).toContain('foms-prod-page__btn--ghost');
      expect(find(BOX).getAttribute('aria-hidden')).toBe('true');
      expect(sentOf(seen)).toEqual([]);
    }
  });

  it('Tab 은 창 안에서만 돈다', async () => {
    const back: Step = () => { document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true, cancelable: true })); };
    const seen = await parts('sheet-lead-17', [], [click(UNDO), key('Tab'), key('Tab'), back, key('a'), () => find(YES).focus(), key('Tab')]);
    expect(seen.shots.slice(1).map(([, { focus }]) => (focus.includes('confirm-yes') ? 'yes' : 'no'))).toEqual(['no', 'yes', 'no', 'yes', 'yes', 'yes', 'no']);
  });

  it('적은 글을 그대로 보이고, 고른 쪽만 부른다', async () => {
    const ask = (more: object): Step => callParts((own) => own.confirm({
      title: '물음', yes: '예', go: () => say('go'), cancel: () => say('cancel'), ...more }));
    const seen = await parts('sheet-lead-17', [], [
      ask({ body: '설명', no: '아니요', opener: document.body }), GUARD, click(YES), ask({ opener: null }), GUARD, click(NO, 1),
      ask({ cancel: undefined }), key('Escape'), ask({ body: '열린 채 다시' }), ask({}), GUARD, click(NO, 0)]);
    expect(said(seen)).toEqual([true, 'go', true, 'cancel', true, true, true, 'cancel']);
    expect(seen.shots[1]?.[1].html).toContain('설명');
    expect(seen.shots[1]?.[1].html).toContain('아니요');
    expect(textOf(`${NO}.foms-btn`)).toBe('취소');
    expect(find('[data-foms-sheet-confirm-body]').hidden).toBe(true);
  });

  it('누른 단추가 사라졌으면 초점을 옮기지 않는다', async () => {
    const seen = await parts('sheet-lead-17', [], [click(UNDO), GUARD, () => find(UNDO).remove(), click(NO, 1)]);
    expect(seen.shots[4]?.[1].focus).not.toContain('foms-prod-page__btn--ghost');
  });

  it('창이 떠난 뒤에는 자판을 가두지 않는다', async () => {
    const seen = await parts('sheet-lead-17', [], [click(UNDO), () => find(BOX).remove(), key('Tab'), key('Escape')]);
    expect(seen.log.filter(([kind, name]) => kind === 'reached' && name === 'keydown')).toEqual([['reached', 'keydown', false], ['reached', 'keydown', false]]);
  });

  it('창이 없는 화면이면 false 를 준다', async () => {
    const seen = await parts('sheet-lead-17', [], [callParts((own) => own.confirm({ title: '물음', yes: '예', go: () => say('go') }))], {
      before: () => find(BOX).remove(),
    });
    expect(said(seen)).toEqual([false]);
  });

  it('영어 화면의 둘째 단추는 닫기다', async () => {
    const seen = await parts('sheet-english-1', [], [callParts((own) => own.confirm({ title: 'Q', yes: 'Y', go: () => say('go') }))]);
    expect(said(seen)).toEqual([true]);
    expect(textOf(`${NO}.foms-btn`)).toBe('Close');
  });
});

/** 공정이 꺼져 있던 것으로 바꾼다. */
const off = (name: string): void => find(step(name)).setAttribute('aria-pressed', 'false');

describe('공정 칸', () => {
  it('도면이 있는 주문은 보내지 않고 까닭만 보인다', async () => {
    const seen = await parts('sheet-lead-17', [], [click(step('cut'))], { before: () => off('cut') });
    expect(sentOf(seen)).toEqual([]);
    expect([textOf(MESSAGE), find(MESSAGE).hidden]).toEqual([PER_SHEET, false]);
  });

  it('카드로 작업한 파트와 글 칸이 없는 화면은 서버에 묻는다', async () => {
    const cards = (): void => { off('cut'); plant({ parts: { cut: part(true, 2) } }); };
    const noBox = (): void => { off('cut'); find(MESSAGE).remove(); };
    const noData = (): void => { off('cut'); find('[data-foms-sheet-parts]').setAttribute('data-foms-sheet-parts', '{깨짐'); };
    for (const before of [cards, noBox, noData]) {
      const seen = await parts('sheet-lead-17', [refuse('못 합니다', 400)], [click(step('cut'))], { before });
      expect(sentOf(seen)).toEqual([saveOf('cut', true)]);
    }
  });

  it('부른 쪽이 준 할 일을 한 번 부른다', async () => {
    const seen = await parts('sheet-lead-17', [], [callParts((own) => {
      const button = document.createElement('button');
      const ask = (done: boolean): void => own.beforeToggle(page(), button, done, () => say('go'), () => say('no'));
      button.setAttribute('data-step-key', 'cut');
      ask(false);
      ask(true);
      plant({ parts: { cut: part(true, 1) } });
      ask(true);
      own.beforeToggle(page(), find(step('cut')), true, () => say('go'));
      plant({ parts: null });
      own.beforeToggle(page(), button, true, () => say('go'));
    })]);
    expect(said(seen)).toEqual(['go', 'no', 'go', 'go', undefined]);
  });

  it('완료를 끄면 칸 대신 보기 줄을 보이고 새 자료를 심는다', async () => {
    const answer = {
      parts: { cut: part(false, 2) }, sheets: 5, fix: { n: 1 }, complete_ready: false,
      steps: [{ key: 'cut', done: false }, { key: 'assemble', done: true }],
    };
    const seen = await parts('sheet-lead-17', [ok(answer)], [click(step('cut'))]);
    expect(sentOf(seen)).toEqual([saveOf('cut', false)]);
    expect(find('[data-foms-sheet-hand-after="cut"]').hidden).toBe(false);
    expect(find('[data-foms-sheet-hand-after="assemble"]').hidden).toBe(true);
    expect(document.querySelector(step('cut'))).toBeNull();
    expect(partData()).toEqual({ parts: answer.parts, sheets: 5, fix: { n: 1 } });
  });

  it('저장한 결과에 자료가 없으면 글만 지우고 알린다', async () => {
    const heard: unknown[] = [];
    const listen = (): void => page().addEventListener('foms:sheet-steps', (event) => { heard.push((event as CustomEvent).detail); });
    const draw = (payload: unknown): Step => callParts((own) => own.render(page(), payload));
    const kept = { parts: { cut: part(false, 0) }, per_sheet: '새 안내', steps: null };
    const none = { ...kept, steps: [null] };
    await parts('sheet-lead-17', [], [draw(null), draw({ steps: [] }), draw(kept), draw(none)], {
      before: () => { listen(); plant({ fix: 1 }); find(MESSAGE).textContent = '앞 글'; } });
    expect(heard.slice(-4)).toEqual([{}, { steps: [] }, kept, none]);
    expect(textOf(MESSAGE)).toBe('');
    expect(partData()).toEqual({ parts: kept.parts, per_sheet: '새 안내', sheets: 1 });
    await parts('sheet-lead-17', [], [draw(kept)], { before: () => find('[data-foms-sheet-parts]').removeAttribute('data-foms-sheet-parts') });
    expect(document.querySelector('[data-foms-sheet-parts]')).toBeNull();
  });

  it('카드 때문에 막은 까닭은 공정 칸 아래에, 나머지는 상태 줄에 보인다', async () => {
    const answers = ['PART_USES_CARDS', 'STEP_SET_BY_CARDS', 'STEP_PER_SHEET', 'OTHER'].map((code): [number, unknown] => (
      [409, { success: false, error: `${code} 까닭`, data: { code } }]));
    const shown: string[][] = [];
    const press: Step[] = [click(step('cut')), () => { shown.push([textOf(MESSAGE), textOf(STATUS)]); }];
    await parts('sheet-lead-17', answers, [...press, ...press, ...press, ...press]);
    expect(shown.slice(-4).map(([message]) => message)).toEqual(['PART_USES_CARDS 까닭', 'STEP_SET_BY_CARDS 까닭', 'STEP_PER_SHEET 까닭', 'STEP_PER_SHEET 까닭']);
    expect(shown.slice(-1)[0]?.[1]).toContain('OTHER 까닭');
  });

  it('까닭이 적힌 자리를 차례로 찾는다', async () => {
    const seen = await parts('sheet-lead-17', [], [
      { data: { code: 'STEP_PER_SHEET', message: '둘째' }, message: '셋째' }, { data: { data: { code: 'STEP_PER_SHEET' } }, message: '셋째' },
      { data: { code: 'STEP_PER_SHEET' } }, { data: {} }, null].map((result) => callParts((own) => [own.refused(page(), result), textOf(MESSAGE)])));
    expect(said(seen)).toEqual([[true, '둘째'], [true, '셋째'], [true, ''], [false, ''], [false, '']]);
  });
});

const why = async (pageName: string, data: Parameters<typeof plant>[0] | null): Promise<unknown> => (
  said(await parts(pageName, [], [callParts((own) => own.why(page()))], { before: () => { if (data) plant(data); } }))[0]);

describe('제작 완료를 못 하는 까닭', () => {
  it('회색 단추를 누르면 남은 도면을 센다', async () => {
    const pressed = async (name: string): Promise<Seen> => parts(name, [], [together(click(COMPLETE))]);
    expect(sentOf(await pressed('sheet-lead-1'))).toEqual([]);
    expect(textOf(`${STATUS} .fpp-why`)).toBe('미완료가 있어요 — 재단 2장 · 조립 3장 · 검수 3장');
    expect([find(STATUS).classList.contains('is-bad'), find(STATUS).classList.contains('is-ok')]).toEqual([true, false]);
  });

  it('카드를 쓰지 않은 주문은 남은 공정 이름을 댄다', async () => {
    expect(await why('sheet-lead-17', { parts: { cut: part(false, 0), assemble: part(false, 1), inspect: part(false, 1) } }))
      .toBe('검수까지 끝나야 제작 완료할 수 있어요. (남은 공정: 조립 · 검수)');
    expect(await why('sheet-lead-17', null)).toBeNull();
  });

  it('도면이 없거나 자료가 없는 주문을 가린다', async () => {
    expect(await why('sheet-lead-1', { sheets: 0, parts: { cut: part(true, 1, 0) } })).toBe('도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요.');
    expect(await why('sheet-lead-1', { sheets: 0, parts: { cut: part(true, 1, 1) } })).toBe('미완료가 있어요 — 재단 1장');
    expect(await why('sheet-lead-1', { parts: { edge: part(true, 1), cut: part(true, 0) } })).toBeNull();
    expect(await why('sheet-lead-1', { per_sheet: '', parts: { cut: part(false, 1) } })).toBeNull();
    expect(await why('sheet-lead-1', { parts: null })).toBeNull();
  });

  it('영어 화면이면 영어로 댄다', async () => {
    expect(await why('sheet-english-1', { parts: { cut: part(true, 1), assemble: part(true, 2) } })).toMatch(/^[^가-힣]+1[^가-힣]+2[^가-힣]*$/);
    expect(await why('sheet-english-1', { per_sheet: 'x', parts: { cut: part(false, 1) } })).toMatch(/^[^가-힣]+$/);
  });

  it('보일 자리가 없으면 아무 일도 하지 않는다', async () => {
    const seen = await parts('sheet-lead-1', [], [callParts((own) => own.showWhy(null, '까닭'))]);
    expect(changed(seen)).toEqual([false]);
  });
});
