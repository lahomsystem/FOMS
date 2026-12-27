/** 사진 보이기 · 크게 보기 · 올리기가 옛 양식과 같은지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { OpenOrder } from '../../../frontend/measure_form/model';
import * as photos from '../../../frontend/measure_form/photos';
import { cut, delayed, json, page } from '../support/server';
import { both, wait } from './support/old-form-d';
import type { Reply, Side, Work } from './support/old-form-d';

const LIST = 'GET /api/orders/7/attachments';
const UPLOAD = 'POST /api/orders/7/attachments';
const FILES = [
  { url: '/a.jpg', view_url: '/a-view.jpg', small_url: '/a-small.jpg', filename: '거실 "앞" <1>.jpg', download_url: '/a-down', key: 'k1' },
  { url: '/b.MP4', storage_key: 'k2' }, { view_url: '/c', filename: 'c.mov' }, {},
];
const listed: Reply = () => json({ success: true, attachments: FILES });
const ok: Reply = () => json({ success: true });

async function sameAsOld(work: Partial<Work> & Pick<Work, 'act'>): Promise<unknown[]> {
  const given = { ...work, replies: { [LIST]: listed, [UPLOAD]: ok, ...work.replies } };
  const { before, after } = await both(['renderPhotos', 'openPhoto', 'uploadFiles'], photos, given);
  expect(after).toStrictEqual(before);
  return after;
}

const told = (seen: unknown[]): string[] => (seen as string[][]).filter(([what]) => what === '안내').map(([, text]) => text ?? '');
const sentParts = (seen: unknown[]): string[] => (seen as [string, string, { method?: string; body?: unknown }?][])
  .filter(([what, , init]) => what === '요청' && init?.method === 'POST').map(([, , init]) => JSON.stringify(init?.body));

/** 사진 고르는 칸. `names` 는 직원이 고른 파일이다. */
function picked(names: string[], kind: string): HTMLInputElement {
  const input = document.createElement('input');
  input.setAttribute('data-tmf-upload', kind);
  Object.defineProperty(input, 'files', { value: names.map((name) => new File(['x'], name)) });
  return input;
}
const upload = (names: string[], kind = 'scene') => (side: Side): void => { side.run('uploadFiles', picked(names, kind)); };

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  vi.unstubAllGlobals();
  for (const name of ['compressImageFile', 'fomsIsPhotoCategory', 'GlobalImageViewer']) Reflect.deleteProperty(window, name);
  vi.useRealTimers();
});

describe('사진 보이기', () => {
  it('사진과 동영상 칸이 옛것과 같다', async () => {
    const seen = JSON.stringify(await sameAsOld({ act: (side) => { side.run('renderPhotos'); } }));
    expect(seen).toContain('/a-small.jpg');
    expect(seen.match(/foms-tmf__photo-video(?![-\w])/g)).toHaveLength(2);
  });

  it('사진이 없거나 답이 잘못되어도 옛것과 같다', async () => {
    for (const reply of [() => json({ success: true, attachments: [] }), () => json({ success: false, attachments: FILES }), () => json(null),
      () => json({ success: true, attachments: '글' }), () => page(500), () => cut] as Reply[]) {
      expect(JSON.stringify(await sameAsOld({ replies: { [LIST]: reply }, act: (side) => { side.run('renderPhotos'); } }))).toContain('foms-tmf__photo-empty');
    }
  });

  it('기다리는 사이 다른 주문을 열거나 화면이 사라지면 그리지 않는다', async () => {
    const leaves = [(side: Side) => { side.open({ ...side.order, orderId: '8' }); }, (side: Side) => { side.open(null); },
      () => { document.querySelector('[data-tmf-photos]')?.remove(); }];
    for (const leave of leaves) {
      for (const answer of [json({ success: true, attachments: FILES }), cut]) {
        let late = delayed();
        const seen = await sameAsOld({
          replies: { [LIST]: () => late.reply },
          act: async (side) => { late = delayed(); side.run('renderPhotos'); await wait(); leave(side); late.send(answer); await wait(); },
        });
        expect(JSON.stringify(seen)).not.toContain('foms-tmf__photo');
      }
    }
  });
});

describe('크게 보기', () => {
  const act = (side: Side): void => { for (const at of [0, 1, 2, 3, 9]) side.run('openPhoto', at); };

  it('크게 보는 창에 같은 사진을 넘기고, 창이 없으면 새 탭에 연다', async () => {
    const opened = vi.spyOn(window, 'open').mockReturnValue(null);
    const order = { photos: FILES as unknown as OpenOrder['photos'] };
    await sameAsOld({ order, act });
    expect(opened.mock.calls.slice(3)).toEqual(opened.mock.calls.slice(0, 3));
    expect(opened).toHaveBeenCalledTimes(6);
    const open = vi.fn();
    Reflect.set(window, 'GlobalImageViewer', { open });
    await sameAsOld({ order, act });
    await sameAsOld({ order: { photos: [] }, act });
    expect(open).toHaveBeenCalledTimes(10);
    expect(open.mock.calls.slice(5)).toEqual(open.mock.calls.slice(0, 5));
    expect(opened).toHaveBeenCalledTimes(6);
    opened.mockRestore();
  });
});

describe('사진 올리기', () => {
  it('고른 차례대로 한 장씩, 종류와 제품 번호를 붙여 올린다', async () => {
    const scene = sentParts(await sameAsOld({ act: upload(['1.jpg', '2.jpg']) }));
    expect(scene).toEqual(['1.jpg', '2.jpg'].map((name) => JSON.stringify([['file', name], ['category', 'site']])));
    const item = await sameAsOld({ order: { activeItem: 2 }, act: upload(['1.jpg'], 'item') });
    expect(sentParts(item)).toEqual([JSON.stringify([['file', '1.jpg'], ['category', 'measurement'], ['item_index', '2']])]);
    await sameAsOld({ act: (side) => { document.querySelector('[data-tmf-photo-cat]')?.remove(); upload(['1.jpg'])(side); } });
  });

  it('다 올리면 사진 고르는 칸을 비워 같은 사진을 또 고를 수 있게 한다', async () => {
    const left: string[] = [];
    await sameAsOld({
      act: async (side) => {
        const input = picked(['1.jpg'], 'scene');
        input.value = '1.jpg';
        side.run('uploadFiles', input);
        await wait();
        left.push(input.value);
      },
    });
    expect(left).toEqual(['', '']);
  });

  it('고른 사진이 없거나 고칠 수 없는 주문이면 올리지 않는다', async () => {
    expect(sentParts(await sameAsOld({ act: upload([]) }))).toEqual([]);
    expect(sentParts(await sameAsOld({ order: { structured: {} }, act: upload(['1.jpg']) }))).toEqual([]);
    expect(sentParts(await sameAsOld({ act: (side) => { side.open(null); upload(['1.jpg'])(side); } }))).toEqual([]);
  });

  it('줄여서 올리고, 줄이지 못하면 원본을 올린다', async () => {
    const shrink = vi.fn((file: File, _options: object): Promise<File | null> => {
      if (file.name === '2.jpg') return Promise.reject(new Error('못 줄임'));
      return Promise.resolve(file.name === '3.jpg' ? null : new File(['x'], `작은-${file.name}`));
    });
    Reflect.set(window, 'compressImageFile', shrink);
    const act = upload(['1.png', '2.jpg', '3.jpg']);
    expect(sentParts(await sameAsOld({ act })).join()).toMatch(/작은-1.png.*"2.jpg.*"3.jpg/);
    Reflect.set(window, 'fomsIsPhotoCategory', (category: string) => category === 'site');
    await sameAsOld({ act });
    await sameAsOld({ act: upload(['1.png'], 'item') });
    const options = shrink.mock.calls.map(([, given]) => given);
    expect(options.slice(0, 3)).toEqual(options.slice(3, 6));
    expect(options.slice(6, 9)).toEqual(options.slice(9, 12));
    expect(options[6]).toEqual({ quality: 0.8, pngToJpeg: true });
    expect(options.slice(12)).toEqual(Array(2).fill({ quality: 0.8, pngToJpeg: false }));
  });

  it('몇 장이 실패해도 나머지를 올리고 몇 장인지 알린다', async () => {
    const bad: Reply[] = [() => json({ success: false }, 400), () => json(null), () => page(500), () => cut];
    for (const reply of bad) {
      let count = 0;
      const some = await sameAsOld({
        replies: { [UPLOAD]: (sent) => { count += 1; return count === 1 ? reply(sent) : ok(sent); } },
        act: (side) => { count = 0; upload(['1.jpg', '2.jpg', '3.jpg'])(side); },
      });
      expect(told(some).pop()).toBe('사진 2/3 업로드 (실패 1)');
      expect(told(await sameAsOld({ replies: { [UPLOAD]: reply }, act: upload(['1.jpg']) })).pop()).toBe('사진 0/1 업로드 (실패 1)');
    }
  });

  it('최종 도면이 있으면 한 번만 묻고, 올리겠다고 하면 남은 사진까지 올린다', async () => {
    const act = upload(['1.jpg', '2.jpg']);
    const final = (message?: string): Reply => () => json({ success: false, error: 'DRAWING_FINAL_EXISTS', message }, 409);
    const asked = vi.fn((_text?: string) => false);
    vi.stubGlobal('confirm', asked);
    expect(sentParts(await sameAsOld({ replies: { [UPLOAD]: final('최종 도면 있음.') }, act }))).toHaveLength(2);
    expect(asked.mock.calls).toEqual(Array(4).fill(['최종 도면 있음. 그래도 올릴까요?']));
    asked.mockReset().mockReturnValue(true);
    vi.stubGlobal('confirm', asked);
    let count = 0;
    const seen = await sameAsOld({
      replies: { [UPLOAD]: (sent) => { count += 1; return count === 1 ? final()(sent) : ok(sent); } },
      act: (side) => { count = 0; act(side); },
    });
    expect(sentParts(seen).map((parts) => parts.includes('ack_drawing_final'))).toEqual([false, true, true]);
    expect(asked).toHaveBeenCalledTimes(2);
    vi.stubGlobal('confirm', asked);
    expect(sentParts(await sameAsOld({ replies: { [UPLOAD]: final() }, act }))).toHaveLength(3);
    Reflect.set(window, 'compressImageFile', () => Promise.resolve(new File(['x'], '줄인 것.jpg')));
    const again = sentParts(await sameAsOld({ replies: { [UPLOAD]: final() }, act }));
    expect(again.filter((parts) => parts.includes('줄인 것.jpg'))).toHaveLength(3);
  });

  it('올리는 사이 다른 주문을 열어도 처음 주문에 끝까지 올리고, 새 주문에는 알리지 않는다', async () => {
    let late = delayed();
    let count = 0;
    const seen = await sameAsOld({
      replies: { [UPLOAD]: () => { count += 1; return count === 1 ? late.reply : json({ success: true }); } },
      act: async (side) => {
        late = delayed();
        count = 0;
        upload(['1.jpg', '2.jpg'])(side);
        await wait();
        side.open({ ...side.order, orderId: '8' });
        late.send(json({ success: true }));
      },
    });
    expect(sentParts(seen)).toHaveLength(2);
    expect(told(seen)).toEqual(['사진 업로드 중… (0/2)']);
  });
});
