/** 사진 올리기와 사진 칸 준비. */

import '../../../../static/js/foms/as-photo-input.js';
import { afterEach, expect, it, vi } from 'vitest';
import { prepPhotoInput, uploadPhotos } from '../../../../frontend/shell/bridges/photos';

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function cameraInput(): HTMLInputElement {
  const input = document.createElement('input');
  input.type = 'file';
  input.setAttribute('capture', 'environment');
  return input;
}

it('적은 것을 그대로 넘기고 올린 결과를 돌려준다', async () => {
  const result = { ok: 1, total: 1, results: [{ success: true }] };
  const upload = vi.fn(async () => result);
  vi.stubGlobal('fomsUploadOrderAttachmentsBatch', upload);
  const options = { orderId: 7, files: [new File(['a'], 'a.jpg')], category: 'as', asLogId: 3 };

  expect(await uploadPhotos(options)).toBe(result);
  expect(upload.mock.calls).toEqual([[options]]);
});

it('올리는 스크립트가 아직 없으면 null 을 돌려준다', async () => {
  expect(await uploadPhotos({ orderId: 7, files: [] })).toBeNull();
});

it.each([
  ['Mozilla/5.0 (Linux; Android 14)', 'image/*,video/*,application/x-foms-gallery'],
  ['Mozilla/5.0 (iPhone)', 'image/*,video/*'],
])('%s 에서 갤러리도 고를 수 있게 한다', (agent, accept) => {
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(agent);
  const input = cameraInput();

  prepPhotoInput(input);

  expect([input.hasAttribute('capture'), input.accept]).toEqual([false, accept]);
});

it('준비하는 스크립트가 아직 없으면 사진 칸을 그대로 둔다', () => {
  vi.stubGlobal('fomsPrepAsPhotoInput', undefined);
  const input = cameraInput();

  prepPhotoInput(input);

  expect(input.getAttribute('capture')).toBe('environment');
});
