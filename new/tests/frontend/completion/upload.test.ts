/** 끝난 집에 사진을 더 올리기. 몇 장이 올라갔는지 잘못 알리면 빠진 사진을 아무도 모른다. */

import { expect, it, vi } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import { LIST, listAnswer, openCompletion, order, photos } from './completion-screen';

const VIEWER = '.foms-cmp-viewer';
const PICKER = 'input[type="file"]';
const FILES = ['가.jpg', '나.jpg'].map((name) => new File(['사진'], name, { type: 'image/jpeg' }));

type Upload = (request: Record<string, unknown>) => Promise<{ ok: number }>;

/** 사진 창을 열고 [사진 더 올리기]를 누른 데까지. */
async function openPicker(upload: Upload, directUpload = false) {
  const batch = vi.fn(upload);
  const screen = await openCompletion({ canUpload: true, directUpload }, {
    orders: [order({ photo_count: 1, construction_photos: photos(['가']) })],
  });
  vi.stubGlobal('fomsUploadOrderAttachmentsBatch', batch);
  await press(screen.root, '[data-cmp-view="101"]');
  await press(document, '[data-viewer-upload]');
  return { ...screen, batch };
}

async function choose(files: File[]): Promise<void> {
  const picker = need<HTMLInputElement>(document, PICKER);
  Object.defineProperty(picker, 'files', { value: files });
  picker.dispatchEvent(new Event('change'));
  await settled();
}

it('고른 사진을 그 집의 시공 사진으로 올리고, 다 올라가면 창을 닫고 목록을 새로 받는다', async () => {
  const { root, server, toasts, batch } = await openPicker(() => Promise.resolve({ ok: 2 }), true);
  server.on(LIST, () => listAnswer({ orders: [order({ customer_name: '새로 받은 손님' })] }));

  await choose(FILES);

  expect(batch.mock.calls).toEqual([[{
    orderId: 101, files: FILES, folder: 'orders/101/attachments', category: 'construction', useDirectUpload: true,
  }]]);
  expect(toasts).toEqual(['사진 2장을 올리는 중입니다', '사진 2장을 더 올렸습니다']);
  expect(document.querySelector(VIEWER)).toBeNull();
  expect(textOf(root, '[data-cmp-detail]')).toContain('새로 받은 손님');
});

it('몇 장만 올라가면 몇 장이 빠졌는지 알 수 있게 알린다', async () => {
  const { toasts } = await openPicker(() => Promise.resolve({ ok: 1 }));

  await choose(FILES);

  expect(toasts.slice(-1)[0]).toBe('사진 2장 가운데 1장만 올라갔습니다');
});

it('올리다가 끊기면 보던 창을 닫지 않고 다시 올릴 수 있게 둔다', async () => {
  vi.spyOn(console, 'error').mockReturnValue(undefined);
  const { server, toasts } = await openPicker(() => Promise.reject(new TypeError('Failed to fetch')));

  await choose(FILES);

  expect(toasts.slice(-1)[0]).toBe('사진을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.');
  expect(textOf(document, `${VIEWER} strong`)).toBe('시험손님가 · #101');
  expect(need<HTMLButtonElement>(document, '[data-viewer-upload]').disabled).toBe(false);
  expect(server.sentTo(LIST)).toHaveLength(1);
});

it('올리는 동안에는 단추를 다시 누를 수 없다', async () => {
  await openPicker(() => new Promise(() => undefined));

  await choose(FILES);

  expect(need<HTMLButtonElement>(document, '[data-viewer-upload]').disabled).toBe(true);
});

it('고르지 않고 닫으면 아무것도 올리지 않는다', async () => {
  const { toasts, batch } = await openPicker(() => Promise.resolve({ ok: 0 }));

  await choose([]);

  expect(batch).not.toHaveBeenCalled();
  expect(toasts).toEqual([]);
});

it.each([
  ['안드로이드', 'Mozilla/5.0 (Linux; Android 14; SM-S918N)', 'image/*,video/*,application/x-foms-gallery'],
  ['아이폰', 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)', 'image/*,video/*'],
])('%s에서는 카메라가 아니라 앨범에서 여러 장을 고르게 한다', async (_phone, userAgent, accept) => {
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(userAgent);
  await openPicker(() => Promise.resolve({ ok: 0 }));

  const picker = need<HTMLInputElement>(document, PICKER);

  expect(picker.accept).toBe(accept);
  expect(picker.multiple).toBe(true);
  expect(picker.hasAttribute('data-foms-no-capture')).toBe(true);
  await choose([]);
});

it('시공 기사는 오늘 카드에서 바로 올린다', async () => {
  const batch = vi.fn<Upload>(() => Promise.resolve({ ok: 2 }));
  const { root, server } = await openCompletion({ view: 'field', canUpload: true }, { orders: [order()] });
  vi.stubGlobal('fomsUploadOrderAttachmentsBatch', batch);

  await press(root, '[data-cmp-upload="101"]');
  await choose(FILES);

  expect(batch.mock.calls[0]?.[0]).toMatchObject({ orderId: 101, useDirectUpload: false });
  expect(server.sentTo(LIST)).toHaveLength(2);
});

it('올리지 못하는 직원에게는 올리기 단추가 없다', async () => {
  const { root } = await openCompletion({}, { orders: [order({ photo_count: 1, construction_photos: photos(['가']) })] });

  await press(root, '[data-cmp-view="101"]');

  expect(need(document, VIEWER).querySelector('[data-viewer-upload]')).toBeNull();
});
