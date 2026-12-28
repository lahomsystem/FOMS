/** 그림 저장. 저장 스크립트를 진짜로 싣고 본다. */

import '../../../../static/js/runtime/save-image.js';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { saveImage } from '../../../../frontend/shell/bridges/save-image';

/** 내려받기를 누른 링크의 [파일 이름, 주소]. */
let saved: [string, string][] = [];

beforeEach(() => {
  saved = [];
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push([this.download, this.getAttribute('href') ?? '']);
  });
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:picture');
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function canvasGiving(blob: Blob | null): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.toBlob = (done) => done(blob);
  return canvas;
}

it.each([
  ['그림 파일', new Blob(['png'])],
  ['그림판', canvasGiving(new Blob(['png']))],
])('%s 을 적은 이름으로 내려받는다', async (_what, image) => {
  expect(await saveImage(image, '출고.png')).toBe(true);
  expect(saved).toEqual([['출고.png', 'blob:picture']]);
});

it('그림을 만들지 못하면 까닭을 그대로 던진다', async () => {
  await expect(saveImage(canvasGiving(null), '출고.png')).rejects.toThrow('기기 메모리가 부족해 이미지를 만들지 못했습니다.');
  expect(saved).toEqual([]);
});

it('옛 태블릿 앱에서 서버가 거절하면 서버가 말한 까닭을 그대로 던진다', async () => {
  vi.stubGlobal('FomsTabletApp', { app: '0.4.2' });
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ success: false, error: '그림이 너무 큽니다.' }))));

  await expect(saveImage(new Blob(['png']), '출고.png')).rejects.toThrow('그림이 너무 큽니다.');
  expect(saved).toEqual([]);
});

it('저장 스크립트가 이 화면에 없으면 false 를 돌려준다', async () => {
  vi.stubGlobal('FomsSaveImage', undefined);

  expect(await saveImage(new Blob(['png']), '출고.png')).toBe(false);
  expect(saved).toEqual([]);
});
