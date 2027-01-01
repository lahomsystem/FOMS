/** 검수 사진 올리기 창을 옛 `inspect-upload` · `inspect-photos` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { statusText } from './board-parts-scene';
import { type Answer, type Step, changed, click, fire, key, ok, refuse, together, wait } from './home-screen';
import { UP, choose, closeUp, errorIn, inspected, listed, openUp, photo, requests, save, seed, shownPhotos, textIn, uploaded } from './inspect-scene';

const open = openUp('1/1');
const pick = (...names: string[]): Step => choose(UP, ...names);
const hidden = (): boolean => need<HTMLElement>(document, UP).hidden !== false;

describe('올리기 창', () => {
  it('고른 사진을 한 장씩 올리고 카드에 적는다', async () => {
    const seen = await inspected([listed(), uploaded('a'), uploaded('b')], [open, pick('1.jpg', '2.jpg'), save, wait(6000)]);
    expect(seen.shots[2]?.[1].html).toContain('사진 2장 저장');
    expect(requests(seen).map(([method, url]) => `${method} ${url}`)).toEqual([
      'GET /api/production/inspect-photos?order_id=1&drawing_key=orders%2F1%2Fdrawing%2F1.png', 'POST /api/production/inspect-photos', 'POST /api/production/inspect-photos',
    ]);
    expect(requests(seen)[1]?.[2]).toEqual([['order_id', '1'], ['drawing_key', 'orders/1/drawing/1.png'], ['file', '1.jpg']]);
    expect(shownPhotos('1/1')).toEqual(['a', 'b']);
    expect(hidden()).toBe(true);
    expect(statusText()).toBe('검수 사진을 저장했습니다');
    expect(seen.log.filter(([kind]) => kind === 'revoke')).toEqual([['revoke', 'blob:1'], ['revoke', 'blob:2']]);
  });

  it.each<[string, () => Promise<File>, string]>([
    ['줄인 사진을 보낸다', async () => new File(['s'], 'small.jpg', { type: 'image/jpeg' }), 'small.jpg'],
    ['줄이지 못하면 원본을 보낸다', () => Promise.reject(new Error('x')), '1.jpg'],
  ])('%s', async (_name, answer, sent) => {
    const compress = vi.fn((_file: File, _options: object) => answer());
    const seen = await inspected([listed(), uploaded('a')], [open, pick('1.jpg'), save], { before: () => vi.stubGlobal('compressImageFile', compress) });
    expect(compress.mock.calls.map(([file, options]) => [file.name, options])).toContainEqual(['1.jpg', { quality: 0.8, pngToJpeg: true }]);
    expect(requests(seen)[1]?.[2]).toContainEqual(['file', sent]);
    expect(shownPhotos('1/1')).toEqual(['a']);
  });

  it('새 사진을 다 올린 뒤에 뺀 사진을 지운다', async () => {
    const seen = await inspected([listed('old', 'keep'), uploaded('new'), ok({})], [
      open, click(`${UP} [data-pp-insp-rm]`), pick('1.jpg', '2.jpg'), click(`${UP} [data-pp-insp-rm]`, 2), save,
    ], { before: () => seed('1/1', { photos: [photo('old'), photo('keep')] }) });
    expect(requests(seen).map(([method]) => method)).toEqual(['GET', 'POST', 'DELETE']);
    expect(requests(seen)[2]?.[1]).toBe('/api/production/inspect-photos/old');
    expect(shownPhotos('1/1')).toEqual(['keep', 'new']);
  });

  it('중간에 끊기면 남은 사진만 같은 번호로 다시 올린다', async () => {
    const seen = await inspected([listed(), uploaded('a'), 'cut', uploaded('b')], [open, pick('1.jpg', '2.jpg'), save, save]);
    expect(seen.shots[3]?.[1].html).toContain('연결이 끊겨 저장하지 못했어요. 다시 연결되면 한 번 더 눌러 주세요.');
    const keys = seen.log.filter(([kind]) => kind === 'fetch').map(([, , init]) => (init as { headers?: Record<string, string> }).headers?.['Idempotency-Key']);
    expect(keys[2]).toBe(keys[3]);
    expect(keys[1]).not.toBe(keys[2]);
    expect(shownPhotos('1/1')).toEqual(['a', 'b']);
  });

  it.each<[string, Answer, string]>([
    ['너무 크면', [413, 'Too Large'], '사진이 너무 커요. 크기를 줄여 올려 주세요.'],
    ['서버가 거절하면', refuse('제작 완료한 주문이에요.'), '제작 완료한 주문이에요.'],
    ['까닭 없이 거절하면', [500, {}], '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'],
    ['답이 JSON 이 아니면', [200, '<html>'], '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'],
  ])('%s 까닭을 적고 창을 그대로 둔다', async (_name, answer, text) => {
    await inspected([listed(), answer], [open, pick('1.jpg'), save]);
    expect(errorIn(UP)).toBe(text);
    expect(textIn(`${UP} [data-pp-insp-save]`)).toBe('사진 1장 저장');
    expect(hidden()).toBe(false);
  });

  it('다른 사람이 먼저 지운 사진은 지운 것으로 친다', async () => {
    const gone: Answer = [404, { success: false, error: '없는 사진', data: { code: 'NOT_FOUND' } }];
    const other: Answer = [403, { success: false, error: '지울 수 없는 사진이에요.', data: { code: 'DENIED' } }];
    const before = (): void => seed('1/1', { photos: [photo('old')] });
    const out = click(`${UP} [data-pp-insp-rm]`);
    await inspected([listed('old'), gone], [open, out, save], { before });
    expect(shownPhotos('1/1')).toEqual([]);
    await inspected([listed('old'), other], [open, out, save], { before });
    expect(errorIn(UP)).toBe('지울 수 없는 사진이에요.');
  });

  it('두 번 누르거나 저장하는 동안 닫거나 빼도 한 번만 올린다', async () => {
    const out = fire(() => need(document, `${UP} [data-pp-insp-rm]`), () => new MouseEvent('click', { bubbles: true }));
    const seen = await inspected([listed(), uploaded('a')], [open, pick('1.jpg'), together(save, save, closeUp, out, pick('2.jpg'), key('Escape'))]);
    expect(requests(seen)).toHaveLength(2);
    expect(shownPhotos('1/1')).toEqual(['a']);
  });

  it('고른 것이 없으면 저장하지 않는다', async () => {
    const seen = await inspected([listed()], [open, save]);
    expect(requests(seen)).toHaveLength(1);
    expect(hidden()).toBe(false);
  });

  it('randomUUID 가 없는 브라우저도 번호를 만든다', async () => {
    const seen = await inspected([listed(), uploaded('a')], [open, pick('1.jpg'), save], { before: () => vi.stubGlobal('crypto', {}) });
    expect(JSON.stringify(seen.log)).toContain('"Idempotency-Key":"insp-1765861200000-'.replace('1765861200000', String(new Date('2026-12-16T14:00:00+09:00').getTime())));
  });
});

const SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';

/** `at` 번째 요청에 답하지 않는다. `partly` 면 머리만 오고 본문이 끊긴 답이다. 돌려준 함수로 늦은 답을 보낸다. */
function silence(at: number, partly: boolean): { before: () => void; late: (answer: unknown) => Step } {
  let send: (value: Response) => void = () => {};
  let body: (value: unknown) => void = () => {};
  const before = (): void => {
    const real = window.fetch;
    let turn = 0;
    vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
      // 기다리는 동안 카드가 바뀌었는지 묻는 요청은 이 시험의 차례에 넣지 않는다.
      if (!url.includes('inspect-photos')) return Promise.reject(new TypeError('끊김'));
      turn += 1;
      const answer = real(url, init);
      if (turn !== at) return answer;
      const slow = { ok: true, status: 200, json: () => new Promise((resolve) => { body = resolve; }) } as unknown as Response;
      return answer.then(() => (partly ? slow : new Promise<Response>((resolve) => { send = resolve; })));
    });
  };
  const late = (answer: unknown): Step => () => {
    body(answer);
    send({ ok: true, status: 200, json: async () => answer } as unknown as Response);
  };
  return { before, late };
}

describe('답이 오지 않을 때', () => {
  it.each<[string, boolean]>([['답이 아예 없으면', false], ['답이 오다 끊기면', true]])('%s 60초 뒤에 풀고, 다시 누르면 같은 번호로 올린다', async (_name, partly) => {
    const quiet = silence(2, partly);
    const seen = await inspected([listed(), uploaded('a'), uploaded('a')], [
      open, pick('1.jpg'), save, wait(59_000), wait(1_500), quiet.late({ success: true, data: { photo: photo('a') } }), save,
    ], { before: quiet.before });
    expect(seen.shots[4]?.[1].html).toContain('저장하는 중…');
    expect(seen.shots[5]?.[1].html).toContain(SLOW);
    expect(seen.shots[5]?.[1].html).toContain('사진 1장 저장');
    expect(seen.shots[6]?.[1].html).toBe(seen.shots[5]?.[1].html);
    const keys = seen.log.filter(([kind]) => kind === 'fetch').map(([, , init]) => (init as { headers?: Record<string, string> }).headers?.['Idempotency-Key']);
    expect(keys[1]).toBe(keys[2]);
    expect(shownPhotos('1/1')).toEqual(['a']);
  });

  it('사진 지우기는 20초 뒤에 푼다', async () => {
    const quiet = silence(2, false);
    const seen = await inspected([listed('old'), ok({})], [open, click(`${UP} [data-pp-insp-rm]`), save, wait(21_000)], {
      before: () => { seed('1/1', { photos: [photo('old')] }); quiet.before(); },
    });
    expect(seen.shots[3]?.[1].html).toContain('저장하는 중…');
    expect(errorIn(UP)).toBe(SLOW);
  });

  it('저장을 누른 뒤에 온 목록은 쓰지 않는다', async () => {
    const quiet = silence(1, false);
    await inspected([listed(), uploaded('a'), 'cut'], [open, pick('1.jpg', '2.jpg'), save, quiet.late({ success: true, data: { photos: [] } })], { before: quiet.before });
    expect(document.querySelectorAll(`${UP} .pp-insw__ph`)).toHaveLength(2);
    expect(shownPhotos('1/1')).toEqual(['a']);
  });
});

describe('저장하지 않은 사진이 있는지', () => {
  it('고른 사진이 있는 동안만 그렇다고 답한다', async () => {
    const answers: unknown[] = [];
    const look: Step = () => { answers.push((window as { fomsUnsaved?: { photos?: () => boolean } }).fomsUnsaved?.photos?.()); };
    const leave: Step = () => { need(document, '[data-foms-prod-home]').remove(); };
    await inspected([listed(), listed()], [look, open, look, pick('1.jpg'), look, closeUp, look, open, pick('2.jpg'), leave, look]);
    const once = [false, false, true, false, false];
    expect(answers).toEqual([...once, ...once]);
  });
});

describe('창을 열 때', () => {
  it('다른 태블릿이 올린 사진까지 보인다', async () => {
    await inspected([listed('a', 'b')], [open]);
    expect(document.querySelectorAll(`${UP} .pp-insw__ph`)).toHaveLength(2);
    expect(shownPhotos('1/1')).toEqual(['a', 'b']);
  });

  it('그사이 고른 사진과 뺀 사진은 그대로 두고 받은 목록과 합친다', async () => {
    const out = fire(() => need(document, `${UP} [data-pp-insp-rm]`), () => new MouseEvent('click', { bubbles: true }));
    const seen = await inspected([listed('old', 'keep', 'other'), uploaded('new'), ok({})], [together(open, out, pick('1.jpg')), save], {
      before: () => seed('1/1', { photos: [photo('old'), photo('keep')] }),
    });
    expect(seen.shots[1]?.[1].html).toContain('올릴 사진 3장');
    expect(requests(seen).map(([method, url]) => `${method} ${url.split('/').pop()?.split('?')[0]}`)).toEqual(['GET inspect-photos', 'POST inspect-photos', 'DELETE old']);
    expect(shownPhotos('1/1')).toEqual(['keep', 'other', 'new']);
  });

  it('카메라를 켠 사이에 목록이 와도 찍은 사진이 들어온다', async () => {
    let camera: HTMLInputElement | null = null;
    const turnOn: Step = () => { camera = document.querySelector(`${UP} [data-pp-insp-file="cam"]`); };
    const shoot = (name: string): Step => () => {
      Object.defineProperty(camera, 'files', { configurable: true, value: [new File(['x'], name, { type: 'image/jpeg' })] });
      camera?.dispatchEvent(new Event('change', { bubbles: true }));
    };
    await inspected([listed('a')], [together(open, turnOn), shoot('1.jpg'), shoot('2.jpg')]);
    expect(document.querySelectorAll(`${UP} .pp-insw__ph`)).toHaveLength(3);
    expect(document.querySelector(`${UP} [data-pp-insp-file="cam"]`)).toBe(camera);
  });

  it('닫았으면 받은 목록을 쓰지 않는다', async () => {
    await inspected([listed('a')], [together(open, closeUp)]);
    expect(shownPhotos('1/1')).toEqual([]);
  });

  it.each<[string, Answer]>([['끊기면', 'cut'], ['거절되면', refuse()], ['빈 답이면', ok(null)]])('목록 받기가 %s 카드에 있던 사진으로 연다', async (name, answer) => {
    const seen = await inspected([answer], [open], { before: () => seed('1/1', { photos: [photo('old', { thumb: '' })] }) });
    expect(seen.log.some(([kind]) => kind === 'warn')).toBe(name !== '빈 답이면');
    expect(hidden()).toBe(false);
  });

  it('안드로이드에서는 삼성 갤러리까지 고르게 한다', async () => {
    await inspected([listed()], [open], { before: () => { vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Android 14'); } });
    expect(need<HTMLInputElement>(document, `${UP} [data-pp-insp-file="gal"]`).accept).toContain('x-foms-gallery');
    expect(need<HTMLInputElement>(document, `${UP} [data-pp-insp-file="cam"]`).accept).toBe('image/*');
  });
});

describe('창을 닫을 때', () => {
  it.each<[string, Step]>([['[닫기]', closeUp], ['창 바깥', click(UP)], ['Esc', key('Escape')]])('%s 로 닫으면 고른 사진을 버리고 연 단추로 돌아간다', async (_name, close) => {
    const seen = await inspected([listed()], [open, pick('1.jpg'), close]);
    expect(hidden()).toBe(true);
    expect(seen.log).toContainEqual(['revoke', 'blob:1']);
    expect(document.activeElement?.hasAttribute('data-pp-insp-add')).toBe(true);
  });

  it('창 안의 빈 곳을 누르거나 다른 키를 누르면 닫지 않는다', async () => {
    await inspected([listed()], [open, click(`${UP} h2`), key('a')]);
    expect(hidden()).toBe(false);
  });

  it('Tab 은 창 안에서만 돈다', async () => {
    const back = fire(() => document.body, () => new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true, cancelable: true }));
    const focus = (selector: string): Step => () => need<HTMLElement>(document, selector).focus();
    const seen = await inspected([listed()], [
      open, key('Tab'), focus(`${UP} [data-pp-insp-save]`), key('Tab'), back, focus('[data-pp-open]'), key('Tab'),
    ]);
    expect(seen.log.filter(([kind, type]) => kind === 'reached' && type === 'keydown').map(([, , stopped]) => stopped)).toEqual([false, true, true, true]);
    expect(changed(seen)[0]).toBe(true);
  });
});

describe('사진 크게 보기', () => {
  it('고른 사진과 저장된 사진을 함께 넘겨 보고, Esc 는 크게 보기만 닫는다', async () => {
    const seen = await inspected([listed('a')], [open, pick('1.jpg'), click(`${UP} [data-pp-insp-dsee]`, 1), key('Escape')]);
    expect(seen.shots[3]?.[1].html).toContain('아직 저장하지 않은 사진');
    expect(document.querySelector('.insp-v')).toBeNull();
    expect(hidden()).toBe(false);
  });
});

describe('영어 화면', () => {
  it('알림과 창 글도 같다', async () => {
    const seen = await inspected([listed(), uploaded('a')], [open, pick('1.jpg'), save], { page: 'board-english' });
    expect(requests(seen)).toHaveLength(2);
    expect(statusText()).not.toBe('');
  });
});
