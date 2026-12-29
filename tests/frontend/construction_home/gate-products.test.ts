import { expect, test } from 'vitest';
import { need, textsOf } from '../support/screen';
import { json } from '../support/server';
import { EVIDENCE, expectSame, good, saved, STRUCTURED, VISIT } from './gate-support';
import type { World } from './gate-support';

const SAVED_PHOTOS = 'GET /api/orders/77/attachments';
const PRODUCTS = [
  { ref: 'p1', name: '신발장', workers: ['시험기사나'], mine: true, photo_ids: [11] },
  { ref: 'p2', name: '안방장', workers: ['시험기사가'], mine: false, photo_ids: [] },
];
const box = (world: World, ref: string): HTMLElement => need(world.sheet, ref
  ? `[data-foms-cgate-thumbs="after"][data-foms-cgate-product="${ref}"]`
  : '[data-foms-cgate-thumbs="after"]:not([data-foms-cgate-product])');
const idsIn = (world: World, ref: string): (string | null)[] => Array.from(box(world, ref).children, (tile) => tile.getAttribute('data-att-id'));

async function upload(world: World, input: HTMLInputElement, id: number): Promise<void> {
  const file = new File(['사진'], `${id}.jpg`, { type: 'image/jpeg' });
  Object.defineProperty(input, 'files', { configurable: true, value: [file] });
  await world.fire(input, 'change');
  const batch = world.batches[world.batches.length - 1];
  batch?.options.onFileDone({ entry: { originalFile: file }, result: { success: true, attachment: { id } } });
  batch?.finish();
  await world.wait(0);
}

test('공동 시공이면 제품마다 사진 칸이 있고, 올린 사진은 그 제품의 것으로 남는다', async () => {
  await expectSame(async (world) => {
    world.server.on(VISIT, () => good({ split: false, items: [], photo_products: PRODUCTS }));
    world.server.on(STRUCTURED, () => saved({ after: [11, 12] }));
    world.server.on(SAVED_PHOTOS, () => json({ success: true, attachments: [{ id: 11, view_url: '/11' }, { id: 12, view_url: '/12' }] }));
    world.server.on(EVIDENCE, () => good({ after: [11, 12, 21] }));
    await world.open();

    expect(textsOf(world.sheet, '[data-foms-cgate-products] .foms-cgate-product__head')).toEqual(['신발장내 제품', '안방장시험기사가']);
    expect(need(world.sheet, '[data-foms-cgate-shared]').hidden).toBe(false);
    expect([idsIn(world, 'p1'), idsIn(world, 'p2'), idsIn(world, '')]).toEqual([['11'], [], ['12']]);

    await upload(world, need(world.sheet, '[data-foms-cgate-input][data-foms-cgate-product="p2"]'), 21);
    await upload(world, need(world.sheet, '[data-foms-cgate-input="after"]:not([data-foms-cgate-product])'), 22);
    await upload(world, need(world.sheet, '[data-foms-cgate-input="before"]'), 23);

    expect([idsIn(world, 'p2'), idsIn(world, '')]).toEqual([['21'], ['12', '22']]);
    expect(world.server.sentTo(EVIDENCE).map(({ body }) => body)).toEqual([
      { kind: 'after', attachment_id: 21, item_ref: 'p2' },
      { kind: 'after', attachment_id: 22, item_ref: 'shared' },
      { kind: 'before', attachment_id: 23 },
    ]);
  });
});

test.each([['빈 목록', () => good({ photo_products: [] })], ['거절', () => json({ success: false, error: '안 됨' }, 500)]])(
  '제품 칸이 없으면(%s) 원래 칸 하나로 올리고, 다음 주문을 열면 앞 주문의 제품 칸이 사라진다',
  async (_, reply) => {
    await expectSame(async (world) => {
      world.server.on(VISIT, () => good({ photo_products: PRODUCTS }));
      await world.open();
      world.server.on(VISIT, reply);
      world.server.on(EVIDENCE, () => good({ after: [31] }));
      await world.open();

      expect(need(world.sheet, '[data-foms-cgate-products]').hidden).toBe(true);
      expect(world.sheet.querySelectorAll('[data-foms-cgate-input="after"]')).toHaveLength(1);
      await upload(world, need(world.sheet, '[data-foms-cgate-input="after"]'), 31);
      expect(world.server.sentTo(EVIDENCE).map(({ body }) => body)).toEqual([{ kind: 'after', attachment_id: 31 }]);
    });
  },
);
