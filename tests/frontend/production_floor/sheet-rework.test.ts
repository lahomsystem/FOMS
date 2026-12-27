import { describe, expect, it, vi } from 'vitest';
import { changed, click, key, ok, play, type Seen, sentOf, type Step, wait } from './home-screen';
import { callRework, find, page, rework, said, say, startRework, textOf } from './sheet-parts-scene';

const BOX = '[data-foms-rework-pick]';
const ROW = '[data-foms-rework-item]';
const NEXT = '[data-foms-rework-next]';
const HINT = '[data-foms-rework-hint]';
const CLOSE = '[data-foms-rework-close]';
const MESSAGE = '[data-foms-rework-msg]';
const TITLE = '#foms-rework-pick-title';
const STATUS = '[data-foms-sheet-status]';
const REASON = '[data-foms-reason-sheet]';
const NOTE = '[data-foms-rework-note]';
const REWORK = click('[data-tablet-sheet-action="production-rework"]');
const UNDO = click('[data-tablet-sheet-action="production-uncomplete"]');
const SUBMIT = click('[data-foms-reason-submit]');
const GUARD = wait(400);
const drawing = (nth: number): string => `orders/24/drawing/${nth}.png`;
const NOTICE = 'foms_sheet_rework_notice';
const kept = (): unknown => JSON.parse(sessionStorage.getItem(NOTICE) ?? 'null');

const ask = (undo = false, button: HTMLElement | null = null): Step => callRework((own) => (
  own[undo ? 'undo' : 'ask'](button ?? find('[data-tablet-sheet-action="production-hold"]'), (picked, note) => say(picked, note))));
/** 도면이 없는 주문은 공정을 고른다. */
const useSteps = (): void => {
  find(BOX).setAttribute('data-foms-rework-pick', 'steps');
  document.querySelectorAll(ROW).forEach((row, nth) => {
    row.setAttribute('data-foms-rework-item', ['cut', 'inspect'][nth] ?? '');
    row.setAttribute('data-foms-rework-word', ['재단', '검수'][nth] ?? '');
  });
};

describe('다시 만들 도면 고르기', () => {
  it('고른 도면을 사유와 함께 보낸다', async () => {
    const seen = await rework('sheet-lead-24', [ok({})], [REWORK, GUARD, click(ROW), click(ROW, 1), click(NEXT), wait(400), SUBMIT]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/24/production/rework', expect.objectContaining({ keys: [drawing(1), drawing(2)] })]]);
    expect(seen.shots[5]?.[1].html).toContain('도면 1 · 2번(2장)을 다시 만들어요. 재단 · 조립 · 검수가 모두 미정으로 돌아가요.');
    expect(find(BOX).getAttribute('aria-hidden')).toBe('true');
  });

  it('하나도 고르지 않으면 다음으로 못 간다', async () => {
    const now: unknown[] = [];
    const look = (): void => { now.push([find(NEXT).matches(':disabled'), find(HINT).hidden]); };
    const seen = await rework('sheet-lead-24', [], [ask(), GUARD, click(NEXT), look, click(ROW), look, click(ROW), look, click(`${BOX} h2`)]);
    expect(now.slice(-3)).toEqual([[true, false], [false, true], [true, false]]);
    expect(said(seen)).toEqual([true]);
  });

  it('연 바로 뒤와 넘긴 바로 뒤의 누름은 버린다', async () => {
    const seen = await rework('sheet-lead-24', [ok({})], [
      REWORK, click(ROW), wait(399), click(ROW), wait(1), click(ROW), REWORK, click(NEXT), SUBMIT, wait(399), SUBMIT, wait(1), SUBMIT]);
    expect(changed(seen).slice(0, 7)).toEqual([true, false, false, false, false, true, false]);
    expect(sentOf(seen)).toHaveLength(1);
    // 아홉 번 가운데 넘긴 바로 뒤의 두 번은 사유 창까지 가지 못한다.
    expect(seen.log.filter(([kind, name]) => kind === 'reached' && name === 'click')).toHaveLength(7);
  });

  it('남의 공장 도면은 고르지 못하고 까닭만 보인다', async () => {
    const lock = (): void => {
      find(ROW).setAttribute('aria-disabled', 'true');
      find(ROW).setAttribute('data-foms-rework-why', '2공장 도면이에요');
    };
    const seen = await rework('sheet-lead-24', [], [ask(), GUARD, click(ROW), click(ROW, 1)], { before: lock });
    expect(seen.shots[1]?.[1].focus).toContain(drawing(2));
    expect(seen.shots[3]?.[1].html).toContain('2공장 도면이에요</p>');
    expect([textOf(MESSAGE), find(MESSAGE).hidden]).toEqual(['', true]);
    const all = (): void => document.querySelectorAll(ROW).forEach((row) => row.setAttribute('aria-disabled', 'true'));
    const closed = await rework('sheet-lead-24', [], [ask(), GUARD, click(ROW)], { before: all });
    expect(closed.shots[1]?.[1].focus).toContain('data-foms-rework-close');
    expect(find(MESSAGE).hidden).toBe(true);
  });

  it('도면이 없는 주문은 공정을 고른다', async () => {
    const seen = await rework('sheet-lead-24', [], [ask(), GUARD, click(ROW, 1), click(NEXT), ask(), GUARD, click(ROW), click(NEXT)], { before: useSteps });
    expect(said(seen)).toEqual([true, [{ steps: ['inspect'] }, '검수를 다시 해요. 그 공정만 미완료로 돌아가요.'],
      true, [{ steps: ['cut'] }, '재단을 다시 해요. 그 공정만 미완료로 돌아가요.']]);
  });

  it('닫기 · 바탕 · Esc 로 닫으면 초점이 돌아가고 아무 일도 하지 않는다', async () => {
    for (const close of [click(CLOSE), click(CLOSE, 1), key('Escape')]) {
      const seen = await rework('sheet-lead-24', [], [ask(), GUARD, click(ROW), close, key('Escape'), key('Tab')]);
      expect(find(BOX).hidden).toBe(true);
      expect(document.activeElement?.getAttribute('data-tablet-sheet-action')).toBe('production-hold');
      expect(said(seen)).toEqual([true]);
    }
    await rework('sheet-lead-24', [], [REWORK, GUARD, () => find('[data-tablet-sheet-action="production-rework"]').remove(), key('Escape')]);
    expect(find(BOX).hidden).toBe(true);
  });

  it('Tab 은 누를 수 있는 단추에서만 돈다', async () => {
    const back: Step = () => { document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true, cancelable: true })); };
    const seen = await rework('sheet-lead-24', [], [ask(), key('Tab'), key('Tab'), key('Tab'), back, key('a')]);
    expect(seen.shots.slice(1).map(([, { focus }]) => /drawing\/(\d)/.exec(focus)?.[1] ?? 'close')).toEqual(['1', '2', 'close', '1', 'close', 'close']);
    await rework('sheet-lead-24', [], [ask(), () => find(BOX).remove(), key('Tab')]);
  });

  it('창이 없으면 false, 이미 떠 있으면 true 를 준다', async () => {
    const without = await rework('sheet-lead-24', [ok({})], [ask(), REWORK, SUBMIT], { before: () => find(BOX).remove() });
    expect(said(without)).toEqual([false]);
    expect(sentOf(without)).toHaveLength(1);
    const alone: Step = callRework((own) => own.ask(null, () => say('go')));
    expect(said(await rework('sheet-lead-24', [], [alone, alone, key('Escape')]))).toEqual([true, true]);
  });
});

describe('완료를 취소할 도면 고르기', () => {
  it('글만 바꿔 같은 창을 쓰고, 닫으면 되돌린다', async () => {
    const seen = await rework('sheet-lead-24', [ok({})], [UNDO, GUARD, click(ROW, 1), click(NEXT), REWORK]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/24/production/uncomplete', { keys: [drawing(2)] }]]);
    expect(seen.shots[1]?.[1].html).toContain('완료를 취소할 도면을 골라 주세요');
    expect(seen.shots[3]?.[1].html).toContain('고른 도면만 검수가 미정으로 돌아가요. 안 고른 도면은 완료 그대로예요.');
    expect([textOf(TITLE), textOf(NEXT)]).toEqual(['다시 만들 도면을 골라 주세요', '다음']);
    expect(said(await rework('sheet-lead-24', [], [ask(true), GUARD, click(ROW), click(NEXT)]))).toEqual([true, [{ keys: [drawing(1)] }, '']]);
  });

  it('도면이 한 장뿐이거나 공정을 고르는 주문이면 고르지 않는다', async () => {
    expect(said(await rework('sheet-lead-17', [], [ask(true)]))).toEqual([false]);
    expect(said(await rework('sheet-lead-24', [], [ask(true)], { before: useSteps }))).toEqual([false]);
  });

  it('창의 글자리가 모자라도 멈추지 않는다', async () => {
    const seen = await rework('sheet-lead-24', [], [ask(true), GUARD, click(ROW), key('Escape')], {
      before: () => [TITLE, NEXT, HINT, MESSAGE].forEach((name) => find(name).remove()) });
    expect(changed(seen)).toEqual([true, false, true, true]);
  });
});

/** 고르는 창은 한글 화면에서 받은 것뿐이라, 표만 심어 영어 화면으로 만든다. */
const english = async (steps: Step[], before?: () => void): Promise<Seen> => {
  const { readFileSync } = await import('node:fs');
  const words = readFileSync('tests/frontend/production_floor/pages/words.json', 'utf8').replace(/\r\n/g, '\n');
  return rework('sheet-lead-24', [], steps, { before: () => { page().setAttribute('data-foms-prod-words', words); before?.(); } });
};

describe('영어 화면', () => {
  it('사유 창에 넘기는 글과 완료 취소 창의 글을 영어로 바꾼다', async () => {
    const seen = await english([ask(true), GUARD, click(CLOSE), ask(), GUARD, click(ROW), click(NEXT)]);
    const opened = document.createElement('div');
    opened.innerHTML = seen.shots[1]?.[1].html ?? '';
    for (const name of [TITLE, NEXT, HINT]) expect(opened.querySelector(name)?.textContent).toMatch(/^[^가-힣]+$/);
    expect(opened.querySelector(NEXT)?.textContent).toBe('Cancel complete');
    expect(JSON.stringify(said(seen)[2])).not.toMatch(/[가-힣]/);
    const steps = await english([ask(), GUARD, click(ROW), click(NEXT)], useSteps);
    expect(JSON.stringify(said(steps)[1])).not.toMatch(/[가-힣]/);
  });

  it('남겨 두는 글도 영어다', async () => {
    await english([callRework((own) => own.done(24, undefined, 'hold'))]);
    expect(JSON.stringify(kept())).not.toMatch(/[가-힣]/);
  });
});

describe('사유 창에 끼우는 한 줄', () => {
  const put = (text?: string): Step => callRework((own) => own.note(text));

  it('줄을 하나만 두고 글을 바꾸며, 비우면 뺀다', async () => {
    const seen = await rework('sheet-lead-24', [], [put('첫 글'), put('둘째 글'), put(''), put()]);
    expect(changed(seen)).toEqual([true, true, true, false]);
    expect(seen.shots[2]?.[1].html).toContain('<p class="fpp-rwk-note" data-foms-rework-note="">둘째 글</p><label');
  });

  it('사유 창이 닫히면 뺀다', async () => {
    const reason = (): HTMLElement => find(REASON);
    await rework('sheet-lead-24', [], [put('글'), () => { reason().hidden = false; }, () => say(textOf(NOTE)), () => { reason().hidden = true; }]);
    expect(document.querySelector(NOTE)).toBeNull();
  });

  it('사유 창이나 끼울 자리가 없으면 아무 일도 하지 않는다', async () => {
    expect(changed(await rework('sheet-lead-24', [], [put('글')], { before: () => find(REASON).remove() }))).toEqual([false]);
    expect(changed(await rework('sheet-lead-24', [], [put('글')], { before: () => find('.foms-reason-sheet__field').remove() }))).toEqual([false]);
  });
});

describe('저장한 뒤 다시 받은 화면의 알림', () => {
  const keep = (text: string | undefined, path: string): Step => callRework((own) => own.done(24, text, path));

  it('단추마다 정한 글을, 수정 제작은 서버가 준 글을 남긴다', async () => {
    const texts: unknown[] = [];
    const paths = ['/production/start', '/production/complete', '/production/uncomplete', '/production/cancel', 'hold', 'unhold', '/production/rework'];
    await rework('sheet-lead-24', [], paths.flatMap((path) => [keep('서버 글', path), () => { texts.push(kept()); }]));
    expect(texts.slice(-7)).toEqual(['제작 시작했어요', '제작 완료했어요', '제작 완료 취소했어요', '제작 시작 취소했어요', '보류했어요', '보류 해제했어요', '서버 글']
      .map((text) => ({ id: '24', text })));
    await rework('sheet-lead-24', [], [keep(undefined, '/production/rework')]);
    expect(kept()).toBeNull();
  });

  const shown = (value: string, steps: Step[] = [], before?: () => void): Promise<Seen> => (
    rework('sheet-lead-24', [], steps, { session: { [NOTICE]: value }, before }));

  it('이 주문의 글이면 한 번 보이고 6초 뒤에 지운다', async () => {
    const seen = await shown(JSON.stringify({ id: 24, text: '제작 시작했어요' }), [wait(5999), wait(1)], () => find(STATUS).classList.add('is-bad'));
    expect(changed(seen)).toEqual([false, true]);
    expect(seen.shots[1]?.[1].html).toContain('제작 시작했어요');
    expect([textOf(STATUS), find(STATUS).className]).toEqual(['', 'foms-prod-page__status']);
    expect(kept()).toBeNull();
  });

  it('그사이 다른 글이 오면 지우지 않는다', async () => {
    await shown(JSON.stringify({ id: '24', text: '보류했어요' }), [() => { find(STATUS).textContent = '새 글'; }, wait(6000)]);
    expect([textOf(STATUS), find(STATUS).classList.contains('is-ok')]).toEqual(['새 글', true]);
  });

  it('다른 주문의 글이나 깨진 글은 버린다', async () => {
    for (const value of [JSON.stringify({ id: '7', text: '보류했어요' }), '{깨짐', 'null', '3']) {
      await shown(value);
      expect(textOf(STATUS)).toBe('');
      expect(sessionStorage.getItem(NOTICE)).toBeNull();
    }
    await shown(JSON.stringify({ id: '24', text: '보류했어요' }), [], () => find(STATUS).remove());
    expect(sessionStorage.getItem(NOTICE)).toBeNull();
  });

  it('브라우저가 기억을 막아도 나머지는 그대로 돈다', async () => {
    const stop = (): never => { throw new Error('막힘'); };
    const seen = await rework('sheet-lead-24', [], [keep('글', 'hold'), ask()], {
      before: () => { vi.stubGlobal('sessionStorage', { getItem: stop, setItem: stop, removeItem: stop }); } });
    expect(said(seen)).toEqual([undefined, true]);
  });
});

it('화면을 떠나면 듣기와 지켜보기를 모두 거둔다', async () => {
  const leave = (): void => {
    const root = page();
    const parent = root.parentElement;
    root.remove();
    document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
    parent?.append(root);
  };
  await play('new', {
    page: 'sheet-lead-24', scripts: ['sheet-rework'], swap: { 'sheet-rework': startRework },
    steps: [callRework((own) => own.note('글')), ask(), GUARD, leave, click(ROW), key('Escape'), () => { find(REASON).hidden = false; }, () => { find(REASON).hidden = true; }],
  });
  expect([find(BOX).hidden, find(ROW).getAttribute('aria-pressed'), textOf(NOTE)]).toEqual([false, 'false', '글']);
});
