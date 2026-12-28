/** 도면에 쓰고 저장하는 화면을 옛 `pen` 과 견준다. */
import { describe, expect, it } from 'vitest';
import { type Seen, changed, click, fire, key, ok, refuse, sentOf, together, type, wait } from './home-screen';
import { act, asked, empty, memos, noteStep, noted, onBoard, restart, shown, startNow, stroke, tool, writing } from './pen-page';

const LINES = stroke(onBoard, [200, 100], [260, 140], [320, 160]);
const saved = ok({ note: { id: 9, version: 1, by: '김철수', at: '12.16 14:00', view_url: '/note/9.png' } });
const toast = (): string => shown('[data-pp-ptoast]').textContent ?? '';
const isEditing = (): boolean => shown('[data-pp-viewer]').classList.contains('is-pen-edit');
const button = (name: string): HTMLButtonElement => shown(`[data-pp-pen="${name}"]`) as HTMLButtonElement;
const card = (): HTMLElement => shown('[data-pp-card]');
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

  it.each([['끊김', 'cut'], ['거절', refuse('안 돼요', 403)], ['글이 아닌 답', [200, '<html>']], ['빈 답', [200, null]], ['성공이 아닌 답', [200, { success: false }]]] as const)(
    '기록을 받지 못하면 닫는다(%s)', async (_, answer) => {
      await writing([], { answers: [answer as never] });
      expect(isEditing()).toBe(false);
      expect(toast()).toContain('연결이 끊겼어요');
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
