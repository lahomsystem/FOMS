/** 그림 종류를 알아보는 AI 가 옛 스크립트와 같은 것을 받고 같은 답을 내는지 본다. 바깥에서 받는 것은 모두 흉내 낸다. */

import { describe, expect, test, vi } from 'vitest';
import { calm } from '../drawing_detail/document';
import { dice, fakeCanvas, LABELS, loadedPicture, sameParts } from './part-kit';
import { HEAD, NAMED, outside, type Outside } from './part-outside';

/** 그림 두 장을 맡기고 답과 바깥에서 일어난 일을 돌려준다. */
const twoPictures = (more?: Outside): Promise<{ log: unknown[]; found: unknown[]; drawn: unknown[]; at: number }> => sameParts(async ({ ai }) => {
  const log: unknown[] = [], drawn = fakeCanvas();
  outside(log, more);
  const pictures = [loadedPicture(300, 100, (at, color) => (at * 7 + color) % 256), loadedPicture(20, 60, () => 90)];
  const found = (await Promise.all(pictures.map((img) => ai.classify(img)))).map((one) => one && { ...one, feat: [...one.feat] });
  await calm();
  return { log, found, drawn, at: ai.threshold() };
});

describe('그림을 알아본다', () => {
  test('모델을 한 번만 받아 두 장을 차례로 돌린다', async () => {
    const { log, found, at } = await twoPictures();
    expect(found).toEqual([expect.objectContaining({ head: 'h7', fv: 'f1-dv2s-8b1f' }), expect.objectContaining({ head: 'h7' })]);
    expect(log.filter((one) => (one as unknown[])[0] === '받는다')).toHaveLength(2);
    expect(at).toBe(0.4);
  });

  test.each<[string, Outside]>([
    ['이미 받아 둔 모델', { shelf: 'full' }],
    ['담아 두지 못하는 브라우저', { shelf: 'broken' }],
    ['담아 두는 곳이 없는 브라우저', { shelf: 'none' }],
    ['실행기를 새로 받는다', { runtime: 'loads' }],
    ['문턱과 판 이름이 없는 분류기', { head: { ...HEAD, threshold: undefined, version: undefined } }],
    ['확신이 모자란다', { head: { ...HEAD, threshold: 0.99 } }],
  ])('%s', async (_, more) => {
    const { found } = await twoPictures(more);
    expect(found.every(Boolean)).toBe(true);
  });

  test.each<[string, Outside]>([
    ['모델을 받지 못한다', { model: 503 }],
    ['분류기를 받지 못한다', { head: null }],
    ['분류기 모양이 다르다', { head: { labels: NAMED } }],
    ['실행기를 받지 못한다', { runtime: 'fails' }],
  ])('%s: 답이 없고 한 번만 알린다', async (_, more) => {
    const { found, log } = await twoPictures(more);
    expect(found).toEqual([null, null]);
    expect(log.filter((one) => (one as unknown[])[0] === '알린다')).toHaveLength(1);
  });

  test('한 장을 못 읽어도 다음 장은 알아보고, 실패한 준비는 다음에 다시 한다', async () => {
    await sameParts(async ({ ai }) => {
      const log: unknown[] = [];
      fakeCanvas();
      outside(log, { model: 503 });
      const failed = await ai.classify(loadedPicture(10, 10));
      outside(log);
      const found = await Promise.all([loadedPicture(0, 0), document.createElement('img'), loadedPicture(9, 9)].map((img) => ai.classify(img)));
      expect([failed, found[0], found[1], !!found[2]]).toEqual([null, null, null, true]);
      return { log, found: found.map((one) => one && one.label) };
    });
  });
});

test('가려진 창에서는 그림 틀을 기다리지 않고, 보이는 창에서는 0.12초까지만 기다린다', async () => {
  const waits = await sameParts(async ({ ai }) => {
    const log: unknown[] = [], frames: unknown[] = [];
    fakeCanvas();
    outside(log);
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    vi.stubGlobal('requestAnimationFrame', (done: unknown) => { frames.push(done); return 1; });
    const ran = (): number => log.filter((one) => (one as unknown[])[0] === '돌린다').length;
    const seen: number[] = [];
    void ai.classify(loadedPicture(9, 9));
    await calm();
    seen.push(ran());
    await vi.advanceTimersByTimeAsync(119);
    seen.push(ran());
    await vi.advanceTimersByTimeAsync(2);
    seen.push(ran());
    vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    void ai.classify(loadedPicture(9, 9));
    await calm();
    return [...seen, ran(), frames.length];
  });
  expect(waits).toEqual([0, 0, 1, 2, 1]);
});

test('모델이 이 브라우저에 있는지', async () => {
  for (const [shelf, answer] of [['full', true], ['empty', false], ['none', false]] as const) {
    expect(await sameParts(async ({ ai }) => { outside([], { shelf }); return ai.cached(); })).toBe(answer);
  }
});

test('칸 짐작과 이름 차례', async () => {
  await sameParts(({ ai }) => {
    const roll = dice(22);
    return [ai.LABELS, ai.KEY_LABELS, ai.UNSURE, ai.FEAT_VERSION, ai.threshold(),
      Array.from({ length: 400 }, () => ai.family(LABELS, LABELS.map(() => (roll.next() < 0.5 ? 0 : roll.next() / 4))))];
  });
});

test('분류기 주소는 서버가 화면에 적어 준 것을 쓴다', async () => {
  const address = '/static/js/drawing/part-head.json?v=9';
  const tag = document.createElement('script');
  tag.setAttribute('data-head-url', address);
  const asked = await sameParts(async ({ ai }) => {
    const log: unknown[] = [];
    outside(log);
    await ai.warm();
    return log.filter((one) => String((one as unknown[])[1]).includes('part-head'));
  }, () => {
    document.body.append(tag);
    vi.spyOn(document, 'currentScript', 'get').mockReturnValue(tag);
  });
  expect(asked).toEqual([['받는다', address, { credentials: 'same-origin' }]]);
});
