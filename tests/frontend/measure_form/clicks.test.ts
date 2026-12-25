/** 양식 안의 단추를 누른 결과가 옛 양식과 같은지 견준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { startClicks } from '../../../frontend/measure_form/form-clicks';
import type { OpenOrder } from '../../../frontend/measure_form/model';
import { setState } from '../../../frontend/measure_form/state';
import { renderActiveTab } from '../../../frontend/measure_form/tabs';
import { json } from '../support/server';
import type { Reply } from '../support/server';
import { oldForm } from './support/old-form-a';
import { FULL_ORDER, openOrder } from './support/old-form-c';
import { pressAll } from './support/old-form-f';
import type { Clickable, Press } from './support/old-form-f';

const READ = 'GET /api/orders/7/structured';
const SAVE = 'PUT /api/orders/7/structured';
const PHOTOS = 'GET /api/orders/7/attachments';
const latest: Reply = () => json({ success: true, mutation_version: 9, structured_data: FULL_ORDER });
const saved: Reply = () => json({ success: true, mutation_version: 10 });
const noPhotos: Reply = () => json({ success: true, attachments: [] });

let leaving: AbortController;
beforeEach(() => { leaving = new AbortController(); });
afterEach(() => { leaving.abort(); vi.unstubAllGlobals(); });

/** 옛 양식과 새 양식을 차례로 누른다. 쉬는 쪽은 연 주문이 없어 누름을 듣지 않는다. */
async function sameAsOld(given: Press): Promise<string> {
  const replies = { [READ]: latest, [SAVE]: saved, [PHOTOS]: noPhotos, ...given.replies };
  const form = oldForm(['renderActiveTab']);
  const old: Clickable = { open: (order) => { form.setState(order); }, draw: () => { form.renderActiveTab?.(); } };
  const before = await pressAll(old, { ...given, replies });
  startClicks(leaving.signal);
  const now: Clickable = { open: (order) => { setState(order as OpenOrder); }, draw: () => { renderActiveTab(); } };
  const after = await pressAll(now, { ...given, replies });
  expect(after).toEqual(before);
  return JSON.stringify(after);
}

const full = (changed: Partial<OpenOrder> = {}): OpenOrder => openOrder(FULL_ORDER, {}, { activeTab: 'order', ...changed });
const button = (attribute: string): string => `<button type="button" id="added" ${attribute}><i id="icon"></i></button>`;

it('제품을 더하면 빈칸이 상담으로 채워지고 자동 저장된다', async () => {
  const result = await sameAsOld({ order: full(), press: ['[data-tmf-add-item]'] });
  expect(result).toContain('"activeItem":2');
  expect(result).toContain('PUT');
  await sameAsOld({ order: openOrder({}, {}, { activeTab: 'order' }), press: ['[data-tmf-add-item]', '[data-tmf-add-item]'] });
});

it('제품을 지우면 고른 제품이 목록 안에 남고, 마지막 하나는 지우지 못한다', async () => {
  for (const at of ['0', '1', '9', '-1', '', '글자']) {
    await sameAsOld({ order: full({ activeItem: 1 }), extra: button(`data-tmf-del-item="${at}"`), press: ['#added'] });
  }
  const three = { items: [{ product_name: '붙박이장' }, { product_name: '신발장' }, { product_name: '화장대' }] };
  const order = openOrder(three, {}, { activeTab: 'order', activeItem: 2 });
  expect(await sameAsOld({ order, extra: button('data-tmf-del-item="0"'), press: ['#added'] })).toContain('"activeItem":1');
  const last = await sameAsOld({ order: full(), extra: button('data-tmf-del-item="0"'), press: ['#added', '#added'] });
  expect(last).toContain('최소 1개 항목이 필요합니다.');
});

it('규격 줄을 더한다', async () => {
  for (const chosen of [0, 1, 9]) {
    await sameAsOld({ order: full(), chosen, extra: button('data-tmf-add-spec-row'), press: ['#added', '#icon'] });
  }
});

it('규격 줄을 지우면 규격 글과 첫 줄 치수를 다시 적는다', async () => {
  const rows = [
    { spec_width: '3000', spec_depth: ' ', spec_height: '2300' }, {}, { spec_width: 0, spec_depth: 350, spec_height: null },
    { spec_width: ' 900 ', spec_height: '2000' },
  ];
  const doc = { items: [{ product_name: '붙박이장', spec: '옛 글', spec_rows: rows }, { product_name: '신발장', spec: '1200*350' }] };
  const order = openOrder(doc, {}, { activeTab: 'order' });
  for (const at of ['0', '1', '3', '4', '-1', '']) {
    await sameAsOld({ order, extra: button(`data-tmf-del-spec-row="${at}"`), press: ['#added'] });
  }
  const all = await sameAsOld({ order, extra: button('data-tmf-del-spec-row="0"'), press: ['#added', '#added', '#added', '#added'] });
  expect(all).toContain('"spec":""');
  for (const chosen of [1, 9]) await sameAsOld({ order, chosen, extra: button('data-tmf-del-spec-row="0"'), press: ['#added'] });
});

it('다른 제품을 누르면 그 제품을 펴고, 저장하지 않는다', async () => {
  const result = await sameAsOld({ order: full(), press: ['[data-tmf-item="1"]', '[data-tmf-item="1"]'] });
  expect(result).not.toContain('PUT');
  await sameAsOld({ order: full({ activeItem: 1 }), extra: button('data-tmf-item'), press: ['#added'] });
});

it('변환 글을 만들고 복사한다', async () => {
  const result = await sameAsOld({ order: full(), press: ['[data-tmf-gen-text]'] });
  expect(result).toContain('변환 텍스트 생성됨');
  await sameAsOld({ order: full(), press: ['[data-tmf-gen-text]', '[data-tmf-copy-text]'] });
});

it('보내기 단추마다 제 요청을 보낸다', async () => {
  for (const name of ['push-measurement', 'push-drawing', 'alimtalk-send', 'share-open']) {
    const result = await sameAsOld({ order: full(), extra: button(`data-tmf-${name}`), press: ['#added'] });
    expect(result).toContain('요청');
  }
});

it('사진을 누르면 그 사진을 연다', async () => {
  const photos = [1, 2].map((id) => ({ id, filename: `${id}.jpg`, file_type: 'image', category: 'measurement', view_url: `/v/${id}`, download_url: `/d/${id}` }));
  const list: Reply = () => json({ success: true, attachments: photos });
  for (const at of ['1', '', '9']) {
    const result = await sameAsOld({ order: full(), extra: button(`data-tmf-photo="${at}"`), press: ['#added'], replies: { [PHOTOS]: list } });
    expect(result.includes('"새 창"')).toBe(at !== '9');
  }
});

it('내 것으로 저장하면 새 번호를 받아 다시 저장하고, 그사이 다른 주문을 열면 그만둔다', async () => {
  const clash = full({ conflict: true, dirty: true });
  const extra = `<div data-tmf-banner>${button('data-tmf-overwrite')}</div>`;
  const result = await sameAsOld({ order: clash, extra, press: ['#added'] });
  expect(result).toContain('PUT');
  const older: Reply = () => json({ success: true, mutation_version: 1 });
  await sameAsOld({ order: clash, extra, press: ['#added'], replies: { [READ]: older } });
  await sameAsOld({ order: clash, extra, press: ['#added'], replies: { [SAVE]: () => json({ success: false, error: '잠시 뒤 다시' }, 500) } });
  const regional = full({ conflict: true, top: { ...clash.top, is_regional: true } });
  expect(await sameAsOld({ order: regional, extra, press: ['#added'] })).toContain('지방주문 구분');
  for (const next of [null, full({ orderId: '8' })]) {
    const left = await sameAsOld({ order: clash, extra, press: ['#added'], after: (form) => { form.open(next); } });
    expect(left).not.toContain('PUT');
  }
});

it('최신 내용을 부를 때 잃을 글이 있으면 먼저 묻는다', async () => {
  const clash = full({ conflict: true, dirty: true });
  const extra = button('data-tmf-refresh');
  const asked = await sameAsOld({ order: clash, extra, press: ['#added'], agree: false });
  expect(asked).toContain('최신 내용을 불러오면 입력한 내용이 사라집니다. 불러올까요?');
  await sameAsOld({ order: clash, extra, press: ['#added'], agree: true });
  expect(await sameAsOld({ order: full(), extra, press: ['#added'] })).not.toContain('물음');
});

it('양식 바깥을 누르거나 화면을 떠난 뒤에는 아무 일도 하지 않는다', async () => {
  expect(await sameAsOld({ order: full(), press: ['#outside button', '#outside'] })).not.toContain('PUT');
  leaving.abort();
  const now: Clickable = { open: (order) => { setState(order as OpenOrder); }, draw: () => { renderActiveTab(); } };
  const result = await pressAll(now, { order: full(), press: ['[data-tmf-add-item]'], replies: { [PHOTOS]: noPhotos } });
  expect(result.left).toMatchObject({ activeItem: 0 });
});
