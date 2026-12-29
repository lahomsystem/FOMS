/** 사진 크게 보기 창: 어떤 사진이 뜨고, 어떻게 넘기고 닫는가. */

import { expect, it, vi } from 'vitest';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { DETAIL, openAs, openCompletion, order, PHONE_LIST, photos, QUEUE, visit } from './completion-screen';
import type { Order, Photo } from '../../../frontend/completion/lib/types';

const VIEWER = '.foms-cmp-viewer';
const FRAME = `${VIEWER} .foms-cmp-viewer__frame`;
const HEAD = `${VIEWER} header strong, ${VIEWER} header span`;
const PLACE = `${VIEWER} header i`;
const SIGN: Photo = { view_url: '/full/사인', small_url: '/small/사인', download_url: '/down/사인', signed_by_name: '시험손님가' };

/** PC 자세히 칸에서 `index` 번째 사진을 눌러 창을 연다. */
async function openViewer(values: Partial<Order>, index = 0) {
  const screen = await openCompletion({}, { orders: [order(values)] });
  await press(screen.root, `${DETAIL} [data-cmp-view="101"][data-index="${index}"]`);
  return screen;
}

/** 화면이 뒤에서 받는 그림을 모은다. */
function catchImages(): HTMLImageElement[] {
  const made: HTMLImageElement[] = [];
  vi.stubGlobal('Image', function Image() {
    const image = document.createElement('img');
    made.push(image);
    return image;
  });
  return made;
}

function sourceOf(image: Element | undefined): string | null | undefined {
  return image?.getAttribute('src');
}

function finishLoading(image: HTMLImageElement | undefined, longSide: number): void {
  if (!image) throw new Error('받는 중인 그림이 없습니다.');
  Object.defineProperty(image, 'naturalWidth', { value: longSide, configurable: true });
  Object.defineProperty(image, 'naturalHeight', { value: longSide / 2, configurable: true });
  image.dispatchEvent(new Event('load'));
}

function pressKey(key: string): void {
  document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
}

function goBack(): void {
  window.dispatchEvent(new PopStateEvent('popstate'));
}

it('흐린 작은 그림이 뜬 뒤 원본을 받아 바꿔 끼우고, 다시 볼 때는 받아 둔 원본을 쓴다', async () => {
  const made = catchImages();
  await openViewer({ construction_photos: photos(['가', '나']) });
  const middle = need<HTMLImageElement>(document, `${FRAME} img`);
  expect(sourceOf(middle)).toBe('/small/가?w=640');

  finishLoading(middle, 640);
  const original = made.find((image) => sourceOf(image) === '/full/가');
  finishLoading(original, 4000);

  expect(need(document, `${FRAME} img`)).toBe(original);
  await press(document, `${VIEWER} [data-viewer-step="1"]`);
  await press(document, `${VIEWER} [data-viewer-step="-1"]`);
  expect(need(document, `${FRAME} img`)).toBe(original);
});

it('서버가 작은 그림 대신 원본을 보냈으면 원본을 또 받지 않는다', async () => {
  const made = catchImages();
  await openViewer({ construction_photos: photos(['가']) });

  finishLoading(need<HTMLImageElement>(document, `${FRAME} img`), 4000);

  expect(made).toEqual([]);
});

it('원본이 늦게 오는 사이 다른 사진으로 넘겼으면 보던 사진을 바꾸지 않는다', async () => {
  const made = catchImages();
  await openViewer({ construction_photos: photos(['가', '나']) });
  finishLoading(need<HTMLImageElement>(document, `${FRAME} img`), 640);
  await press(document, `${VIEWER} [data-viewer-step="1"]`);

  finishLoading(made.find((image) => sourceOf(image) === '/full/가'), 4000);

  expect(sourceOf(need(document, `${FRAME} img`))).toBe('/small/나?w=640');
});

it('앞뒤 사진은 넘기기 전에 미리 받아 둔다', async () => {
  const made = catchImages();

  await openViewer({ construction_photos: photos(['가', '나', '다', '라']) });

  expect(made.map(sourceOf)).toEqual(['/small/라?w=640', '/small/나?w=640']);
});

it('동영상은 재생할 수 있게 띄우고, 아래 줄에는 재생 표시를 둔다', async () => {
  await openViewer({ construction_photos: [...photos(['영상'], { file_type: 'video/mp4' }), ...photos(['나'])] });

  const video = need(document, `${FRAME} video`);

  expect(sourceOf(video)).toBe('/full/영상');
  expect(video.hasAttribute('controls')).toBe(true);
  expect(textsOf(document, `${VIEWER} [data-viewer-go]`)).toEqual(['▶', '']);
});

it('다음 · 앞 단추와 좌우 키로 끝에서 처음으로 돌아가며 넘긴다', async () => {
  await openViewer({ construction_photos: photos(['가', '나', '다']) }, 1);
  const places = [textOf(document, PLACE)];

  await press(document, `${VIEWER} [data-viewer-step="1"]`);
  places.push(textOf(document, PLACE));
  await press(document, `${VIEWER} [data-viewer-step="1"]`);
  places.push(textOf(document, PLACE));
  pressKey('ArrowLeft');
  places.push(textOf(document, PLACE));
  pressKey('ArrowRight');
  places.push(textOf(document, PLACE));

  expect(places).toEqual(['2 / 3장', '3 / 3장', '1 / 3장', '3 / 3장', '1 / 3장']);
});

it('고객 사인은 시공 사진 뒤에 붙고, 사진 장수에는 세지 않는다', async () => {
  await openViewer({ construction_photos: photos(['가', '나']), signature: SIGN });
  expect(textOf(document, PLACE)).toBe('1 / 2장');

  await press(document, `${VIEWER} [data-viewer-go="2"]`);

  expect(textOf(document, PLACE)).toBe('고객 사인 · 시험손님가');
  expect(sourceOf(need(document, `${FRAME} img`))).toBe('/full/사인');
  expect(need(document, `${VIEWER} a[download]`).getAttribute('href')).toBe('/down/사인');
});

it('자세히 칸의 사인을 누르면 사인부터 보인다', async () => {
  const { root } = await openCompletion({}, { orders: [order({ construction_photos: photos(['가', '나']), signature: SIGN })] });

  await press(root, `${DETAIL} .foms-cmp-signbox`);

  expect(textOf(document, PLACE)).toBe('고객 사인 · 시험손님가');
});

it('사진 창에 그 집의 메모와 보고 있는 사진의 원본 주소를 보인다', async () => {
  await openViewer({
    construction_photos: photos(['가', '나']), completion_note: '문 높이 맞춤', remaining_summary: '손잡이 한 개',
  }, 1);

  expect(textsOf(document, HEAD)).toEqual(['시험손님가 · #101', '12-16 시공2 / 2장']);
  expect(textOf(document, `${VIEWER} .foms-cmp-viewer__memo-body`)).toBe('문 높이 맞춤');
  expect(textOf(document, `${VIEWER} .foms-cmp-vaside`)).toContain('손잡이 한 개');
  expect(need(document, `${VIEWER} a[download]`).getAttribute('href')).toBe('/down/나');
});

it('사진을 누르면 확대할 수 있는 창에 같은 차례의 사진을 연다', async () => {
  await openViewer({ construction_photos: photos(['가', '나']) }, 1);
  const open = vi.fn();
  vi.stubGlobal('GlobalImageViewer', { open, close: () => undefined });

  await press(document, `${FRAME} img`);

  expect(open.mock.calls).toEqual([[[
    { view_url: '/full/가', filename: '가.jpg', key: 'key-가' }, { view_url: '/full/나', filename: '나.jpg', key: 'key-나' },
  ], 1]]);
});

it('확대 창이 떠 있을 때 뒤로 가면 확대 창만 닫히고, 한 번 더 가면 사진 창이 닫힌다', async () => {
  await openViewer({ construction_photos: photos(['가']) });
  const big = document.createElement('div');
  big.id = 'global-image-viewer';
  big.setAttribute('aria-hidden', 'false');
  document.body.append(big);
  vi.stubGlobal('GlobalImageViewer', { open: () => undefined, close: () => { big.remove(); } });

  pressKey('Escape');
  expect(document.querySelector(VIEWER)).not.toBeNull();
  goBack();
  expect(big.isConnected).toBe(false);
  expect(document.querySelector(VIEWER)).not.toBeNull();

  goBack();
  expect(document.querySelector(VIEWER)).toBeNull();
});

it.each([
  ['닫기 단추', () => { need(document, `${VIEWER} [data-viewer-close]`).click(); }],
  ['Esc 키', () => { pressKey('Escape'); }],
  ['사진 바깥', () => { need(document, VIEWER).click(); }],
])('%s로 닫으면 창을 열 때 쌓은 뒤로 가기도 하나 되돌린다', async (_way, close) => {
  const back = vi.spyOn(window.history, 'back').mockReturnValue(undefined);
  await openViewer({ construction_photos: photos(['가']) });

  close();
  await settled();

  expect(document.querySelector(VIEWER)).toBeNull();
  expect(back).toHaveBeenCalledTimes(1);
  goBack();
});

it('방문한 날의 사진 창은 그날 사진만 보이고, 여기서는 올리지 못한다', async () => {
  const { root } = await openCompletion({ canUpload: true }, {
    as_visits: [visit({ photo_count: 2, photos: photos(['가', '나']) })],
  });
  await press(root, `${QUEUE} [data-cmp-pick="asv-1"]`);

  await press(root, `${DETAIL} [data-cmp-vview="asv-1"][data-index="1"]`);

  expect(textsOf(document, HEAD)).toEqual(['시험손님다 · #301', '12-16 AS2 / 2장']);
  expect(textOf(document, `${VIEWER} .foms-cmp-viewer__memo-body`)).toBe('경첩 교체');
  expect(document.querySelector('[data-viewer-upload]')).toBeNull();
});

it('단추로 닫자마자 다른 사진을 열면, 늦게 끝난 뒤로 가기가 새 창을 닫지 않는다', async () => {
  vi.spyOn(window.history, 'back').mockReturnValue(undefined);
  const { root } = await openViewer({ construction_photos: photos(['가', '나']) });
  await press(document, `${VIEWER} [data-viewer-close]`);
  await press(root, `${DETAIL} [data-cmp-view="101"][data-index="1"]`);

  goBack();

  expect(textOf(document, PLACE)).toBe('2 / 2장');
});

it('AS 사진 창에는 고객 사인이 끼지 않는다', async () => {
  const { root } = await openCompletion({}, {
    orders: [openAs({ construction_photos: photos(['고장'], { category: 'as' }), signature: SIGN })],
  });

  await press(root, `${DETAIL} [data-cmp-view="201"]`);

  expect(textOf(document, PLACE)).toBe('1 / 1장');
  expect(document.querySelector(`${VIEWER} [data-viewer-go]`)).toBeNull();
});

it.each([
  ['AS 담당이 누르면 그날 사진을 열고', true, '시험손님다 · #301'],
  ['영업이 누르면 주문 상세로 가고', false, ''],
])('폰에서 다녀온 AS 를 %s 다른 창은 뜨지 않는다', async (_name, asInstaller, title) => {
  const { root } = await openCompletion({ view: 'sales', asInstaller }, { as_visits: [visit({ photo_count: 1, photos: photos(['가']) })] });
  await press(root, '[data-tab="done"]');
  const row = need(root, `${PHONE_LIST} .foms-cmp-row.is-visit`);
  row.addEventListener('click', (event) => { event.preventDefault(); });

  await press(root, `${PHONE_LIST} .foms-cmp-row.is-visit`);

  expect(document.querySelector(`${VIEWER} strong`)?.textContent?.trim() ?? '').toBe(title);
  expect(row.getAttribute('href')).toBe(asInstaller ? null : '/edit/301?open=erp-order');
});

it('공동 시공한 집은 폰 사진 창에도 기사마다 맡은 제품을 적는다', async () => {
  await openViewer({ construction_photos: photos(['가']), worker_items: [{ name: '시험기사가', items: ['안방장'] }] });

  expect(textsOf(document, `${VIEWER} .foms-cmp-viewer__memo .foms-cmp-who`)).toEqual(['시험기사가 안방장']);
});
