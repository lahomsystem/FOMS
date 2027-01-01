/** 도면에 쓰고 저장하는 화면을 옛 `pen` 과 견준다. */
import { describe, expect, it } from 'vitest';
import { type Answer, type Seen, type Step, changed, click, fire, key, ok, refuse, sentOf, together, type, wait } from './home-screen';
import { act, asked, empty, memos, noteStep, noted, onBoard, restart, shown, startNow, stroke, tool, writing } from './pen-page';

const LINES = stroke(onBoard, [200, 100], [260, 140], [320, 160]);
const saved = ok({ note: { id: 9, version: 1, by: '김철수', at: '12.16 14:00', view_url: '/note/9.png' } });
const toast = (): string => shown('[data-pp-ptoast]').textContent ?? '';
const isEditing = (): boolean => shown('[data-pp-viewer]').classList.contains('is-pen-edit');
const button = (name: string): HTMLButtonElement => shown(`[data-pp-pen="${name}"]`) as HTMLButtonElement;
const card = (): HTMLElement => shown('[data-pp-card]');
const picture = (): HTMLImageElement => shown('[data-pp-v-img]') as HTMLImageElement;
const UNREAD = '생산 기록을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const NO_ANSWER = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
const TO_OLD = '도면이 바뀌어서 이전 기록으로 저장했어요.';
const payloads = (seen: Seen): Record<string, unknown>[] => seen.log.filter(([kind]) => kind === 'Blob').map(([, [text]]: any) => JSON.parse(text));

describe('쓰기를 연다', () => {
  it('기록을 받는 동안에는 쓰지 못하고, 받으면 원본 위에 얹는다', async () => {
    const seen = await writing([...LINES], { answers: [noted()] });
    expect(sentOf(seen)[0]).toEqual(['GET', expect.stringMatching(/^\/api\/production\/drawing-notes\?order_id=\d+&drawing_key=/), null]);
    expect(isEditing()).toBe(true);
    expect(document.querySelectorAll('[data-pp-ink] [data-pp-o]')).toHaveLength(2);
    expect(shown('[data-pp-pen-title]').textContent).toMatch(/^도면 \d+\/\d+ · 생산 기록$/);
    expect(seen.shots[2]?.[0].focus).toContain('pp-pb--plain');
  });

  it.each([
    ['끊김', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
    ['거절', refuse('안 돼요', 403), '안 돼요'],
    ['글이 아닌 답', [200, '<html>'], UNREAD],
    ['빈 답', [200, null], UNREAD],
    ['성공이 아닌 답', [200, { success: false }], UNREAD],
  ] as const)('기록을 받지 못하면 닫고 까닭을 말한다(%s)', async (_, answer, text) => {
    await writing([], { answers: [answer as never] });
    expect([isEditing(), toast()]).toEqual([false, text]);
  });

  it('가벼운 그림이 있으면 그 위에 쓴다', async () => {
    await writing([], { more: () => card().setAttribute('data-big-url', '/big/1.webp') });
    expect(picture().getAttribute('src')).toBe('/big/1.webp');
  });

  it('그림을 받지 못하거나 너무 늦으면 잠긴 채 두지 않고 닫는다', async () => {
    const broken = fire(picture, () => new Event('error'));
    const never = (): void => { Object.defineProperty(picture(), 'complete', { value: false, configurable: true }); };
    await writing([broken], { more: never });
    expect([isEditing(), toast()]).toEqual([false, '그림을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.']);
    await writing([wait(20000)], { more: never });
    expect([isEditing(), toast()]).toEqual([false, NO_ANSWER]);
  });

  it('쓸 준비가 됐으면 그 뒤로는 그만 지켜본다', async () => {
    await writing([wait(25000)], { answers: [noted()] });
    expect(isEditing()).toBe(true);
  });

  it('받는 사이 그만두면 늦게 온 기록을 버리고, 쓰는 중에는 또 열지 않는다', async () => {
    const opened: unknown[] = [];
    await writing([startNow(opened), act('cancel'), together(startNow(opened), act('cancel')), together(startNow(opened), act('cancel'), startNow(opened))],
      { answers: [empty, noted(), noted(), empty] });
    expect(opened.slice(4)).toEqual([false, true, true, true]);
    expect([isEditing(), document.querySelectorAll('[data-pp-ink] [data-pp-o]').length]).toEqual([true, 0]);
  });

  it('쓰기 줄이 없는 창에서는 열지 않는다', async () => {
    const seen = await writing([], { answers: [], more: () => shown('[data-pp-pedit]').remove() });
    expect(sentOf(seen)).toEqual([]);
  });
});

describe('저장한다', () => {
  it('기록과 그림을 한 번에 보내고 카드에 적는다', async () => {
    const seen = await writing([...LINES, act('save'), wait(3300)], { answers: [empty, saved] });
    expect(sentOf(seen).map(([method]: any) => method)).toEqual(['GET', 'PUT']);
    expect(payloads(seen)[0]).toMatchObject({ seen_version: 0, base_w: 1478, base_h: 1000, objects: [{ type: 'pen' }] });
    expect([card().getAttribute('data-note-id'), card().getAttribute('data-note-by')]).toEqual(['9', '김철수']);
    expect(shown('[data-pp-ptag]').textContent).toBe('생산 기록');
    expect([isEditing(), shown('[data-pp-ptoast]').hidden]).toEqual([false, true]);
    expect(card().querySelector('[data-pp-open]')?.getAttribute('aria-label')).toContain(' · 생산 기록');
  });

  it('이미 있던 기록을 고치면 그 번호를 함께 보낸다', async () => {
    const seen = await writing([...LINES, act('save'), click('[data-pp-pen-open]')], { answers: [noted(), saved, noted([], 8)] });
    expect(payloads(seen)[0]).toMatchObject({ seen_version: 7 });
    expect((payloads(seen)[0]?.objects as unknown[]).length).toBe(2);
    expect(document.querySelectorAll('[data-pp-ptag]')).toHaveLength(1);
  });

  it('다 지우고 저장하면 기록을 없앤다', async () => {
    const before = (): void => {
      card().setAttribute('data-note-id', '3');
      const opener = card().querySelector('[data-pp-open]') as HTMLElement;
      opener.setAttribute('aria-label', '도면 1 · 생산 기록');
      opener.insertAdjacentHTML('beforeend', '<span data-pp-ptag></span>');
    };
    const seen = await writing([tool('erase'), onBoard('down', 200, 110), onBoard('up', 0, 0), act('save')], { answers: [noted(), ok(null)], more: before });
    expect(sentOf(seen)[1]).toEqual(['DELETE', '/api/production/drawing-notes', { order_id: expect.any(Number), drawing_key: expect.any(String), seen_version: 7 }]);
    expect(card().hasAttribute('data-note-id')).toBe(false);
    expect(document.querySelector('[data-pp-ptag]')).toBeNull();
    expect(toast()).toBe('생산 기록을 지웠어요. 원본 도면만 남아요.');
  });

  it.each([
    ['다른 곳에서 먼저 저장함', refuse('홍길동 님이 먼저 저장했어요.', 409), '홍길동 님이 먼저 저장했어요.'],
    ['글 없이 번호만', [409, { success: false, data: { code: 'NOTE_CHANGED' } }], '다른 곳에서 먼저 저장했어요. 닫고 다시 열어 주세요.'],
    ['바깥쪽 번호', [403, { success: false, data: null, code: 'PEN_FORBIDDEN' }], '펜 기록은 정해진 사람만 쓸 수 있어요.'],
    ['글이 아닌 까닭', [413, { success: false, data: null, error: { code: 'X' }, message: '너무 커요' }], '너무 커요'],
    ['모르는 번호', [500, { success: false, data: { code: 'X' } }], '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'],
    ['꺼진 기능의 HTML', [404, '<html>없음</html>'], '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'],
    ['성공이라는데 기록이 없음', ok({}), '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'],
    ['끊김', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
  ] as const)('저장하지 못하면 쓴 것을 두고 다시 저장할 수 있다(%s)', async (_, answer, text) => {
    const why = noteStep(toast);
    const seen = await writing([...LINES, act('save'), why, wait(4000), why, act('save')], { answers: [empty, answer as never, saved] });
    expect(memos(seen)).toEqual([text, text]);
    expect(isEditing()).toBe(false);
  });

  it('공용 저장 함수가 없는 화면에서도 같다', async () => {
    for (const answer of [saved, refuse('못 해요', 409), [500, '<html>'], 'cut'] as const) {
      const seen = await writing([...LINES, act('save')], { answers: [empty, answer as never], noWriter: true });
      expect(sentOf(seen)).toHaveLength(2);
    }
  });

  it('위조 막는 값이 있으면 헤더에 싣는다', async () => {
    const seen = await writing([...LINES, act('save')], { answers: [empty, saved], more: () => { Object.assign(window, { fomsCsrfToken: () => '표' }); } });
    expect(JSON.stringify(seen.log)).toContain('"X-CSRFToken":"표"');
  });

  it('그림을 만들지 못하면 보내지 않는다', async () => {
    const broken = [(done: (blob: null) => void) => done(null), () => { throw new Error('막힘'); }];
    for (const toBlob of broken) {
      const seen = await writing([() => { HTMLCanvasElement.prototype.toBlob = toBlob as never; }, ...LINES, act('save')]);
      expect(sentOf(seen)).toHaveLength(1);
      expect([toast(), isEditing()]).toEqual(['저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.', true]);
    }
  });

  it('저장하는 동안에는 아무것도 누르지 못한다', async () => {
    const seen = await writing([...LINES, together(
      act('save'), noteStep(() => [button('save').textContent, button('save').disabled, button('cancel').disabled]),
      act('save'), act('cancel'), tool('erase'), type('[data-pp-width-range]', '8'), () => asked<{ cancel: () => void }>('FomsPen').cancel(),
      ...stroke(onBoard, [300, 100], [340, 140]))], { answers: [empty, refuse()] });
    expect(memos(seen)).toEqual([['저장 중…', true, true]]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(document.querySelectorAll('[data-pp-ink] [data-pp-o]')).toHaveLength(1);
  });

  it('너무 많으면 보내지 않고 알린다', async () => {
    const huge = Array.from({ length: 90 }, () => ({ type: 'text', x: 1, y: 1, fontSize: 38, fill: '#000000', text: '가'.repeat(100000) }));
    const seen = await writing([...LINES, act('save')], { answers: [noted(huge)] });
    expect(sentOf(seen)).toHaveLength(1);
    expect(toast()).toContain('기록이 너무 많아요');
  });
});

describe('쓰는 사이 도면이 바뀐다', () => {
  const replaced = ok({ note: { id: 9, version: 1, by: '김철수', at: '12.16 14:00', view_url: '/note/9.png' }, replaced: true });
  const gone: Answer = [409, { success: false, data: { code: 'DRAWING_NOT_CURRENT' } }];
  const status = (): string => shown('[data-foms-home-status]').textContent ?? '';
  /** 판을 다시 받아 첫 장이 새 도면으로 바뀐 것과 같다. */
  const arrive: Step = () => {
    const fresh = card().cloneNode(true) as HTMLElement;
    fresh.setAttribute('data-key', 'new-key');
    card().replaceWith(fresh);
  };
  const reload = (log: unknown[]) => (): void => {
    Object.assign(window, { __FOMS_PROD_PARTS_BOUND: { flowReload: () => { log.push('다시 받기'); return true; } } });
  };

  it('이전 기록으로 저장했다고 알리고 새 도면을 연다', async () => {
    const calls: unknown[] = [];
    const seen = await writing([...LINES, reload(calls), act('save'), noteStep(() => [shown('[data-pp-viewer]').hidden, status()]), arrive, wait(300)], { answers: [empty, replaced] });
    expect(memos(seen)).toEqual([[true, TO_OLD]]);
    expect(calls).toEqual(['다시 받기', '다시 받기']);
    expect(card().hasAttribute('data-note-id')).toBe(false);
    expect([shown('[data-pp-viewer]').hidden, isEditing(), toast()]).toEqual([false, false, TO_OLD]);
  });

  it('기다리는 사이 다른 곳을 누르면 열지 않는다', async () => {
    const touch = fire(() => document.body, () => new Event('pointerdown', { bubbles: true }));
    await writing([...LINES, reload([]), act('save'), touch, arrive, wait(13000)], { answers: [empty, replaced] });
    expect(shown('[data-pp-viewer]').hidden).toBe(true);
  });

  it('쓰기를 누를 때 바뀌어 있으면 연결이 아니라 도면이 바뀌었다고 말한다', async () => {
    await writing([arrive, wait(300)], { answers: [gone] });
    expect([isEditing(), toast()]).toEqual([false, '도면이 바뀌었어요. 새 도면을 불러올게요.']);
  });

  it('바뀐 도면의 기록은 지우지 않고 새 도면을 연다', async () => {
    await writing([tool('erase'), onBoard('down', 200, 110), onBoard('up', 0, 0), act('save'), arrive, wait(300)], { answers: [noted(), gone] });
    expect([isEditing(), toast()]).toEqual([false, '도면이 바뀌었어요. 새 도면을 불러올게요.']);
  });
});

describe('다른 화면에 알린다', () => {
  /** 옛것과 새것이 낸 알림을 차례대로 모은다. */
  async function heard(steps: Step[], answers: Answer[]): Promise<unknown[]> {
    const details: unknown[] = [];
    await writing(steps, { answers, more: () => document.addEventListener('foms:prod-parts-written', (event) => details.push((event as CustomEvent).detail)) });
    return details;
  }

  it('저장하거나 지우면 알리고, 거절되면 알리지 않는다', async () => {
    const wrote = (action: string): unknown => ({ action, key: expect.any(String) });
    expect(await heard([...LINES, act('save')], [empty, saved])).toEqual([wrote('note-save'), wrote('note-save')]);
    const erase = [tool('erase'), onBoard('down', 200, 110), onBoard('up', 0, 0), act('save')];
    expect(await heard(erase, [noted(), ok(null)])).toEqual([wrote('note-delete'), wrote('note-delete')]);
    expect(await heard([...LINES, act('save')], [empty, refuse()])).toEqual([]);
  });

  it('쓴 것이 있을 때만 저장하지 않은 것이 있다고 답한다', async () => {
    const unsaved = noteStep(() => asked<{ pen: () => boolean }>('fomsUnsaved').pen());
    const typed: Step = () => { (shown('[data-pp-ptext]') as HTMLInputElement).value = '여기'; };
    expect(memos(await writing([unsaved, ...LINES, unsaved, act('save'), unsaved], { answers: [empty, saved] }))).toEqual([false, true, false]);
    expect(memos(await writing([tool('text'), onBoard('down', 200, 100), onBoard('up', 200, 100), unsaved, typed, unsaved]))).toEqual([false, true]);
  });
});

describe('답이 오지 않는다', () => {
  it('저장 답이 없으면 쓴 것을 두고 응답이 없다고 말한다', async () => {
    const slow = (): void => { Object.assign(window, { fomsMutationFetch: () => Promise.resolve({ ok: false, kind: 'timeout', status: 0, data: {} }) }); };
    await writing([...LINES, act('save')], { more: slow });
    expect([isEditing(), button('save').disabled, toast()]).toEqual([true, false, NO_ANSWER]);
  });

  it('답을 못 받은 뒤 더 쓰고 저장하면, 앞의 것을 다시 보내 번호를 맞추고 이어서 저장한다', async () => {
    const more = stroke(onBoard, [200, 300], [260, 340]);
    const seen = await writing([...LINES, act('save'), ...more, act('save')], { answers: [empty, 'cut', saved, saved] });
    expect(sentOf(seen).map(([method]: any) => method)).toEqual(['GET', 'PUT', 'PUT', 'PUT']);
    expect(payloads(seen).map(({ seen_version, objects }) => [seen_version, (objects as unknown[]).length])).toEqual([[0, 1], [1, 2]]);
    expect(isEditing()).toBe(false);
  });

  it('번호를 맞춘 뒤 이어 보낸 저장이 실패해도, 다음 저장은 맞춘 번호로 보낸다', async () => {
    const more = stroke(onBoard, [200, 300], [260, 340]);
    const seen = await writing([...LINES, act('save'), ...more, act('save'), act('save')], { answers: [empty, 'cut', saved, refuse('', 500), saved] });
    expect(payloads(seen).map(({ seen_version }) => seen_version)).toEqual([0, 1, 1]);
    expect(isEditing()).toBe(false);
  });

  it('더 쓰지 않았으면 똑같은 것을 한 번만 다시 보내고, 또 끊기거나 거절되면 쓴 것을 둔다', async () => {
    const same = await writing([...LINES, act('save'), act('save')], { answers: [empty, 'cut', saved] });
    expect([sentOf(same).length, payloads(same).length, isEditing()]).toEqual([3, 1, false]);
    const more = stroke(onBoard, [200, 300], [260, 340]);
    await writing([...LINES, act('save'), ...more, act('save')], { answers: [empty, 'cut', 'cut'] });
    expect([isEditing(), button('save').disabled]).toEqual([true, false]);
    await writing([...LINES, act('save'), ...more, act('save'), act('save')], { answers: [empty, 'cut', refuse('먼저 저장했어요.', 409), saved] });
    expect(isEditing()).toBe(false);
  });
});

describe('그만둔다', () => {
  it('쓴 것이 없으면 바로 닫고 초점을 돌려준다', async () => {
    const seen = await writing([act('cancel')]);
    expect(isEditing()).toBe(false);
    expect(seen.shots.pop()?.[1].focus).toContain('pp-pb--pri');
  });

  it('쓴 것이 있으면 묻고, 계속 쓰거나 버린다', async () => {
    const asking = noteStep(() => shown('[data-pp-pask]').hidden);
    const seen = await writing([...LINES, act('cancel'), asking, act('keep'), asking, key('Escape'), asking, act('drop')]);
    expect(memos(seen)).toEqual([false, true, false]);
    expect([isEditing(), sentOf(seen).length]).toEqual([false, 1]);
    expect(document.querySelector('[data-pp-ink]')).toBeNull();
  });

  it('쓰다 만 글도 쓴 것으로 치고 묻는다', async () => {
    await writing([tool('text'), onBoard('down', 200, 100), onBoard('up', 200, 100), () => { (shown('[data-pp-ptext]') as HTMLInputElement).value = '여기 자름'; }, act('cancel')]);
    expect(shown('[data-pp-pask]').hidden).toBe(false);
    expect(shown('[data-pp-ink]').textContent).toBe('여기 자름');
  });

  it('쓰던 채로 화면을 떠나도, 저장하는 중에 떠나도 같다', async () => {
    const pen = (): { editing: (viewer?: Element) => boolean; inking: () => boolean } => asked('FomsPen');
    const swap = fire(() => document, () => new CustomEvent('foms:main-content-swapped'));
    const leave = (): void => { shown('[data-foms-prod-home]').remove(); };
    const state = noteStep(() => [pen().editing(), pen().editing(document.body), pen().inking()]);
    const seen = await writing([onBoard('down', 200, 100), onBoard('move', 240, 130), state, leave, swap, state]);
    expect(memos(seen)).toEqual([[true, false, true], [true, false, true]]);
    expect(sentOf(await writing([...LINES, together(act('save'), leave, swap)], { answers: [empty, saved] }))).toHaveLength(2);
  });
});

describe('도구를 고른다', () => {
  it('도구 · 색 · 굵기 · 지우개 크기를 고르면 단추가 따라온다', async () => {
    const seen = await writing([
      ...['marker', 'arrow', 'erase', 'white', 'text', 'pen'].map(tool), click('[data-pp-color="#1c62d6"]'), type('[data-pp-width-range]', '7'), ...LINES,
      tool('erase'), click('[data-pp-eraser="large"]'), noteStep(toast), tool('white'), click('[data-pp-wmode="rect"]'),
      noteStep(() => ({ ...localStorage })), type('[data-pp-ptext]', '밀대가 아님')]);
    expect(shown('[data-pp-ink] path:nth-child(2)').getAttribute('stroke-width')).toBe('7');
    expect(memos(seen)).toEqual(['닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요.', expect.objectContaining({ 'foms.production.pen.eraser': 'large' })]);
  });

  it('되돌리고 다시 하고, 바뀐 것이 있을 때만 저장할 수 있다', async () => {
    const state = noteStep(() => ['undo', 'redo', 'save'].map((name) => button(name).disabled));
    const seen = await writing([state, ...LINES, state, act('undo'), state, act('redo'), state, act('save')], { answers: [empty, saved] });
    expect(memos(seen)).toEqual([[true, true, true], [false, true, false], [true, false, true], [false, true, false]]);
  });

  it('글은 Enter 로 넣고 Escape 로 버리고, 다른 곳을 눌러도 넣는다', async () => {
    const field = '[data-pp-ptext]';
    const put = (text: string) => [onBoard('down', 200, 100), onBoard('up', 200, 100), type(field, text)];
    await writing([tool('text'), ...put('하나'), key('a', field), key('Enter', field), ...put('둘'), key('Escape', field),
      ...put('셋'), fire(() => shown(field), () => new Event('blur'))]);
    expect(shown('[data-pp-ink]').textContent).toBe('하나셋');
    expect(isEditing()).toBe(true);
  });

  it('손가락이나 휠로 키운 배율을 보이고, 누르면 화면에 맞춘다', async () => {
    let scale = 2.5;
    const seen = await writing([
      () => { const zoom = asked<{ state: unknown; reset: unknown }>('FomsPartsZoom'); Object.assign(zoom, { state: () => ({ scale }), reset: () => { scale = 1; } }); scale = 2.5; },
      fire(() => shown('[data-pp-v-zoom]'), () => Object.assign(new Event('touchend'), { touches: [], changedTouches: [] })), noteStep(() => button('fit').textContent), act('fit'), noteStep(() => button('fit').textContent),
      fire(() => shown('[data-pp-v-zoom]'), () => new Event('wheel'))]);
    expect(memos(seen)).toEqual(['250%', '100%']);
  });

  it('창 크기가 바뀌면 쓰는 층을 다시 맞춘다', async () => {
    await writing([() => { Object.defineProperty(shown('[data-pp-v-img]'), 'offsetWidth', { value: 400, configurable: true }); }, fire(() => window, () => new Event('resize'))]);
    expect(shown('[data-pp-ink]').style.width).toBe('400px');
  });
});

describe('문서에 한 번만 돈다', () => {
  it('두 번 불려도 한 번만 붙고, 닫았다 다시 열어도 단추가 한 번만 듣는다', async () => {
    const seen = await writing([restart, act('cancel'), click('[data-pp-pen-open]'), ...LINES, act('undo')], { answers: [empty, empty] });
    expect(document.querySelectorAll('[data-pp-ink]')).toHaveLength(1);
    expect(changed(seen).slice(-1)).toEqual([true]);
    expect(button('redo').disabled).toBe(false);
  });

  it('진단을 켠 주소에서만 획 요약을 보낸다', async () => {
    const url = '/erp/production/home?tab=parts&pendebug=1';
    const logs = (seen: Seen): unknown[] => sentOf(seen).filter(([, to]: any) => to === '/api/production/pen-log');
    expect(logs(await writing([...LINES, wait(2100), wait(2100)], { url, answers: [empty, 'cut'] }))).toHaveLength(1);
    expect(logs(await writing([...LINES, wait(2100)], { url, answers: [empty, 'cut'], noWriter: true }))).toHaveLength(1);
    expect(logs(await writing([...LINES, wait(2100)]))).toHaveLength(0);
  });
});
