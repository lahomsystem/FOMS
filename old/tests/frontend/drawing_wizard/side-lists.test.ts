/** 왼쪽 제품 목록과 실측 사진이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { cut, json, page as webPage, type Reply } from '../support/server';
import { drawing, sameInBoth } from './both-wizards';
import { answered, API } from './old-wizard';
import { beforeMinds, click, openMinds, watchAll } from './side-kit';

const PRODUCTS = [
  { index: 0, name: '붙박이장', spec: 'W2400', price: 1200000 }, { index: 1, name: '', spec: '', price: null },
  { index: 2, name: '<b>주방</b>', spec: '<i>', price: 0, no_drawing: true as const }, { index: 3, name: '가'.repeat(60), spec: 'H2300', price: 5 },
  { index: 4, name: '붙박이장', spec: '', price: 7 },
];
const PHOTOS = [
  { key: 'a', filename: 'a.jpg', item_index: null, thumb_url: '/a' }, { key: 'b', filename: '', item_index: 1, thumb_url: '' },
  { key: '', filename: 'c.jpg', item_index: 0, thumb_url: '/c' }, { key: 'd', filename: 'd.jpg', item_index: -1, thumb_url: '/d' },
  { key: 'e', filename: 'e.jpg', item_index: 0, thumb_url: '/e' },
];
const row = (index: number): void => { document.querySelector<HTMLElement>(`[data-product-index="${index}"]`)!.click(); };
const photos = (): HTMLElement[] => [...document.querySelectorAll<HTMLElement>('.dws-photo')];
const options = (ui: 'v1' | 'v2', more: object = {}): Parameters<typeof sameInBoth>[0] => ({ ui, loaded: { ...drawing([]).loaded, products: PRODUCTS, measure_photos: PHOTOS, ...more } });

test.each(['v1', 'v2'] as const)('제품을 누르면 옛것과 같은 시트로 가거나 새로 만든다(%s)', async (ui) => {
  const replies: Reply[] = [
    () => json({ success: true, data: { defaults: { product_name: '받은 이름', color: '흰색' } } }), () => json({ success: true, data: {} }),
    () => json({ success: false, message: '안 됨' }, 500), () => webPage(502), () => cut,
  ];
  const seen = await sameInBoth(options(ui), async (hands) => {
    await openMinds(hands);
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let turn = 0;
    hands.page.server.on(`GET ${API}`, (one) => replies[turn++ % replies.length]!(one));
    return watchAll(hands, [
      () => undefined, ...[0, 0, 1, 2, 3, 4, 4, 0, 4].map((index) => () => { row(index); }),
      () => { for (let n = hands.state.sheets.length; n < 10; n += 1) hands.state.sheets.push({ ...structuredClone(hands.state.sheets[0]!), id: `더${n}`, product_index: undefined }); hands.state.sheets.forEach((sheet) => { if (sheet.product_index === 1) sheet.product_index = undefined; }); row(1); },
      () => { hands.state.sheets.length = 0; hands.call('syncProductActive'); },
      () => hands.page.server.requests.filter((one) => one.path === API).map((one) => one.query),
    ]);
  }, beforeMinds);
  expect(seen[2]).toContain('받은 이름');
  expect(seen[10]).toContain('시트는 최대 10장까지');
});

test('제품이나 사진이 없거나 볼 수만 있을 때도 옛것과 같다', async () => {
  for (const more of [{ products: [], measure_photos: [] }, { can_save: false }]) {
    await sameInBoth(options('v1', more), async (hands) => {
      await openMinds(hands);
      return watchAll(hands, [() => undefined, () => { document.querySelector<HTMLElement>('.dws-product')?.click(); photos()[0]?.click(); }]);
    }, beforeMinds);
  }
});

test('목록 · 서랍 · 사진 묶음을 접고 펴는 모습이 옛것과 같다', async () => {
  await sameInBoth(options('v1'), async (hands) => {
    await openMinds(hands);
    return watchAll(hands, ['dws-products-toggle', 'dws-btn-panel', 'dws-btn-panel', 'dws-btn-panel', 'dws-products-backdrop', 'dws-products-toggle', 'dws-products-toggle', 'dws-btn-panel', 'dws-photos-toggle', 'dws-photos-toggle', 'dws-photos-toggle']
      .map((id) => () => { click(id); }).concat(() => { row(0); }));
  }, beforeMinds);
});

test('실측 사진을 누르면 옛것처럼 한 번만 복사해 넣고, 실패하면 다시 시도할 수 있다', async () => {
  const replies: Reply[] = [
    () => json({ success: true, data: { key: '넣은 사진.jpg' } }), () => json({ success: true, data: {} }), () => json({ success: false, message: '없는 사진' }, 404), () => cut,
    () => json({ success: true, data: { key: '다시.jpg' } }),
  ];
  const seen = await sameInBoth(options('v2'), async (hands) => {
    await openMinds(hands);
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let turn = 0;
    hands.page.server.on(`POST ${API}/import-attachment`, (one) => replies[turn++ % replies.length]!(one));
    hands.page.brush.sizeOf = () => ({ width: 2000, height: 1000 });
    const sent = (): unknown => hands.page.server.requests.filter((one) => one.path.endsWith('import-attachment')).map((one) => one.body);
    const drag = (broken: boolean): unknown => {
      const said: unknown[] = [], evt = new Event('dragstart');
      const box = { effectAllowed: 'none', setData: (...given: unknown[]) => { if (broken) throw new Error('막힘'); said.push(given); } };
      Object.defineProperty(evt, 'dataTransfer', { value: box });
      photos()[0]!.dispatchEvent(evt);
      return [said, box.effectAllowed];
    };
    return watchAll(hands, [
      () => { photos()[0]!.click(); photos()[0]!.click(); return [sent(), photos()[0]!.className]; }, sent,
      () => { photos()[2]!.click(); return sent(); }, () => { photos()[1]!.click(); }, () => { photos()[3]!.click(); }, () => { photos()[4]!.click(); },
      async () => { document.querySelector<HTMLElement>('.dws-toast-retry')?.click(); await answered(); return sent(); },
      () => { hands.call('onPhotoClick', PHOTOS[0], photos()[0], { x: 900, y: 500 }); }, () => hands.call('importMeasurePhoto', PHOTOS[1], null), () => hands.call('importMeasurePhoto', PHOTOS[1]),
      () => drag(false), () => drag(true), () => { photos()[0]!.dispatchEvent(new Event('dragstart')); return photos().map((one) => one.draggable); },
      () => Object.keys(hands.get<object>('photoDragMap')),
      () => PHOTOS.flatMap((photo) => [-1, 0, 1].map((at) => hands.call('photoVisibleFor', photo, at))),
      () => { window.matchMedia = () => ({ matches: true }) as MediaQueryList; hands.call('renderProducts'); return photos().map((one) => one.draggable); },
      () => { window.matchMedia = (query) => { if (query.includes('hover')) throw new Error('모름'); return { matches: false } as MediaQueryList; }; hands.call('renderProducts'); return photos().map((one) => one.draggable); },
      () => { hands.state.sheets.length = 0; photos()[0]!.click(); },
    ]);
  }, beforeMinds);
  expect(seen[2]).toContain('넣은 사진.jpg');
});
