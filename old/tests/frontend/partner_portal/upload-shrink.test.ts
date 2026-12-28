import { expect, onTestFinished, test, vi } from 'vitest';
import { shrinkFile, shrinkForm } from '../../../frontend/partner_portal/upload/shrink';

const photo = new File(['큰 사진'], '거실.png', { type: 'image/png' });
const small = new File(['작다'], '거실.jpg', { type: 'image/jpeg' });

type Shrink = (file: File, options: object) => Promise<File>;

/** 사진을 줄이는 공용 스크립트가 실려 있는 화면. */
function loadShrinker(shrink: Shrink) {
  const shrinker = vi.fn(shrink);
  vi.stubGlobal('compressImageFile', shrinker);
  onTestFinished(() => { vi.unstubAllGlobals(); });
  return shrinker;
}

test('사진은 직원 화면과 같은 품질로 줄이고 큰 PNG 는 JPG 로 바꾼다', async () => {
  const shrinker = loadShrinker(async () => small);
  expect(await shrinkFile(photo)).toBe(small);
  expect(await shrinkFile(photo, { photo: true })).toBe(small);
  expect(shrinker.mock.calls).toEqual(Array(2).fill([photo, { quality: 0.8, pngToJpeg: true }]));
});

test('도면 초안은 PNG 를 JPG 로 바꾸지 않는다', async () => {
  const shrinker = loadShrinker(async (file) => file);
  await shrinkFile(photo, { photo: false });
  expect(shrinker.mock.calls).toEqual([[photo, { quality: 0.8, pngToJpeg: false }]]);
});

test('사진을 줄이지 못하면 원본을 돌려준다', async () => {
  loadShrinker(() => Promise.reject(new Error('그릴 수 없는 사진')));
  expect(await shrinkFile(photo)).toBe(photo);
});

test('줄이는 스크립트가 실리지 않았으면 원본을 돌려준다', async () => {
  expect(await shrinkFile(photo)).toBe(photo);
});

/** 글 한 칸과 파일 칸 하나가 있는 폼. */
function formWith(files: File[]): HTMLFormElement {
  const form = document.createElement('form');
  form.innerHTML = '<textarea name="text">문이 안 닫힙니다</textarea><input type="file" name="photos" multiple>';
  const list = new DataTransfer();
  files.forEach((file) => list.items.add(file));
  form.querySelector('input')!.files = list.files;
  return form;
}

test('폼의 글은 그대로, 사진은 하나씩 줄여 차례대로 담는다', async () => {
  const second = new File(['둘째 사진'], '주방.png', { type: 'image/png' });
  loadShrinker(async (file) => new File(['작다'], file.name.replace('.png', '.jpg')));
  const body = await shrinkForm(formWith([photo, second]));
  expect(body.get('text')).toBe('문이 안 닫힙니다');
  expect(body.getAll('photos').map((file) => (file as File).name)).toEqual(['거실.jpg', '주방.jpg']);
});

test('폼의 사진을 줄이지 못하면 원본을 담는다', async () => {
  loadShrinker(() => Promise.reject(new Error('그릴 수 없는 사진')));
  const body = await shrinkForm(formWith([photo]));
  expect(body.getAll('photos').map((file) => [(file as File).name, (file as File).size])).toEqual([[photo.name, photo.size]]);
});

test('사진을 고르지 않은 폼은 줄이는 일을 하지 않는다', async () => {
  const shrinker = loadShrinker(async (file) => file);
  const body = await shrinkForm(formWith([]));
  expect(body.get('text')).toBe('문이 안 닫힙니다');
  expect(shrinker).not.toHaveBeenCalled();
});
