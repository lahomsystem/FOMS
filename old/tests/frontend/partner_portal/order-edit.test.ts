import { afterEach, beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import { bindAttachmentLinks, bindInfoSave, bindItemsSave } from '../../../frontend/partner_portal/order/save';
import { need, press, settled, textOf } from '../support/screen';
import { delayed, json, page as notJson, startServer } from '../support/server';

const items = vi.hoisted(() => ({ initItems: vi.fn(), collectItems: vi.fn() }));
const filesOf = vi.hoisted(() => vi.fn());
vi.mock('../../../frontend/partner_portal/items/items', () => items);
vi.mock('../../../frontend/partner_portal/upload/photos', () => ({ filesOf, commonJobs: () => [] }));

const [ITEMS, INFO, PHOTO] = ['PUT /orders/7/items', 'PUT /orders/7/info', 'PATCH /orders/7/attachments/31'];
const TRY_LATER = '저장하지 못했습니다. 잠시 뒤 다시 시도해 주세요.';
const accept = () => json({ success: true, data: null });
const listeners: [string, EventListener][] = [];

beforeEach(() => {
  filesOf.mockReturnValue([]);
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, handler: unknown) => {
    listeners.push([type, handler as EventListener]);
    add(type, handler as EventListener);
  });
});
afterEach(() => {
  listeners.splice(0).forEach(([type, handler]) => document.removeEventListener(type, handler));
  vi.restoreAllMocks();
});

function open(html: string, confirm = true) {
  const page = document.createElement('main');
  page.innerHTML = `<div id="ppStatus"></div>${html}`;
  document.body.append(page);
  const windows = { confirm: vi.fn(() => confirm), alert: vi.fn() };
  const location = { href: '/orders/7', reload: vi.fn() };
  Object.entries({ ...windows, location }).forEach(([name, value]) => vi.stubGlobal(name, value));
  onTestFinished(() => { page.remove(); vi.unstubAllGlobals(); });
  return { page, location, ...windows };
}

function openItems(collected: object, confirm = true) {
  items.collectItems.mockReturnValue({ items: [], photoJobs: [], orphanPhotos: false, ...collected });
  const opened = open(`<div data-pp-items></div><button data-pp-add-item></button>
    <button id="save" data-pp-items-url="/orders/7/items" data-pp-upload-url="/orders/7/files" data-pp-list-url="/list"></button>`, confirm);
  bindItemsSave(need<HTMLButtonElement>(opened.page, '#save'));
  return opened;
}

test('품목 칸을 묶고, 저장하면 목록으로 간다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(ITEMS, () => late.reply);
  const { page, location, confirm } = openItems({ items: [{ product_name: '장' }] });
  expect(items.initItems).toHaveBeenLastCalledWith(need(page, '[data-pp-items]'), page.querySelectorAll('[data-pp-add-item]'));
  await press(page, '#save');
  expect(confirm).toHaveBeenCalledWith('품목을 이대로 저장할까요? 저희 담당자에게 고친 내용이 알려집니다.');
  expect([textOf(page, '#ppStatus'), need<HTMLButtonElement>(page, '#save').disabled]).toEqual(['저장하는 중…', true]);
  late.send(accept());
  await settled();
  expect(server.requests.map(({ body }) => body)).toEqual([{ items: [{ product_name: '장' }] }]);
  expect(location.href).toBe('/list');
});

test('사진을 못 올렸으면 알린 뒤에 목록으로 간다', async () => {
  const server = startServer();
  server.on(ITEMS, accept);
  server.on('POST /orders/7/files', () => json({ success: false, error: '너무 큽니다.' }, 413));
  const { page, location, alert } = openItems({ items: [{}], photoJobs: [{ index: 0, files: [new File(['a'], 'a.pdf')] }] });
  await press(page, '#save');
  await settled();
  expect(alert).toHaveBeenCalledWith('품목은 저장됐지만 일부 사진을 올리지 못했습니다.\n\na.pdf: 너무 큽니다.');
  expect(location.href).toBe('/list');
});

test.each([
  ['제품이 없으면', {}, '제품명을 넣은 제품 항목이 하나 이상 있어야 합니다.'],
  ['이름 없는 항목에 사진이 있으면', { items: [{}], orphanPhotos: true }, '제품명이 없는 항목에 고른 사진이 있습니다. 제품명을 넣어 주세요.'],
])('%s 저장하지 않고 알린다', async (_, collected, words) => {
  const server = startServer();
  const { page, confirm } = openItems(collected);
  await press(page, '#save');
  expect(textOf(page, '#ppStatus')).toBe(words);
  expect(confirm).not.toHaveBeenCalled();
  expect(server.requests).toEqual([]);
});

test('저장하지 않겠다고 하면 그대로 두고, 저장이 거절되면 까닭을 보인다', async () => {
  const server = startServer();
  server.on(ITEMS, () => notJson(502));
  const { page, location, confirm } = openItems({ items: [{}] }, false);
  await press(page, '#save');
  expect(server.requests).toEqual([]);
  confirm.mockReturnValue(true);
  await press(page, '#save');
  expect([textOf(page, '#ppStatus'), need<HTMLButtonElement>(page, '#save').disabled]).toEqual([TRY_LATER, false]);
  expect(location.href).toBe('/orders/7');
});

function openInfo(groups: string, values: Record<string, string>) {
  const fields = Object.entries(values).map(([key, value]) => `<input data-pp-info-key="${key}" value="${value}">`).join('');
  const opened = open(`${fields}<div data-pp-info data-pp-info-groups="${groups}" data-pp-info-url="/orders/7/info">
    <button data-pp-info-save></button><p data-pp-info-status></p></div>`);
  bindInfoSave(need(opened.page, '[data-pp-info]'));
  return opened;
}

const PERSON = { customer_name: ' 고객 ', customer_phone: '연락처', address: '현장' };

test.each([
  ['둘 다', 'info request', { customer_name: '고객', customer_phone: '연락처', address: '현장', requested_construction_date: '날짜' }],
  ['정보만', 'info', { customer_name: '고객', customer_phone: '연락처', address: '현장' }],
  ['희망 시공일만', 'request', { requested_construction_date: '날짜' }],
])('고칠 수 있는 칸(%s)만 보내고 화면은 그대로 둔다', async (_, groups, body) => {
  const server = startServer();
  server.on(INFO, accept);
  const { page, location } = openInfo(groups, { ...PERSON, requested_construction_date: '날짜' });
  await press(page, '[data-pp-info-save]');
  expect(server.requests.map((sent) => sent.body)).toEqual([body]);
  expect(textOf(page, '[data-pp-info-status]')).toBe('저장했습니다.');
  expect(need<HTMLButtonElement>(page, '[data-pp-info-save]').disabled).toBe(false);
  expect(location.reload).not.toHaveBeenCalled();
});

test.each(['customer_name', 'customer_phone', 'address'])('%s 칸이 비면 저장하지 않는다', async (key) => {
  const server = startServer();
  const { page } = openInfo('info', { ...PERSON, [key]: ' ' });
  await press(page, '[data-pp-info-save]');
  expect(textOf(page, '[data-pp-info-status]')).toBe('고객 이름 · 연락처 · 현장 주소를 넣어 주세요.');
  expect(server.requests).toEqual([]);
});

test('정보 저장이 거절되면 까닭을 보이고 다시 누를 수 있다', async () => {
  startServer().on(INFO, () => json({ success: false, error: '지금은 고칠 수 없습니다.' }, 409));
  const { page } = openInfo('request', { requested_construction_date: '날짜' });
  await press(page, '[data-pp-info-save]');
  expect(textOf(page, '[data-pp-info-status]')).toBe('지금은 고칠 수 없습니다.');
  expect(need(page, '[data-pp-info-status]').className).toBe('pp-status--error');
  expect(need<HTMLButtonElement>(page, '[data-pp-info-save]').disabled).toBe(false);
});

function openPhotos(confirm = true) {
  const opened = open(`<div id="ppAttUrl" data-url="/orders/7/attachments/0"></div><div data-pp-photo-zone></div>
    <select data-pp-att-link="31"><option value="">제품 연결</option><option value="0">첫째</option><option value="1">둘째</option></select>
    <button data-pp-att-unlink="31"></button>`, confirm);
  bindAttachmentLinks();
  const select = need<HTMLSelectElement>(opened.page, 'select');
  const choose = async (value: string) => {
    select.value = value;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    await settled();
  };
  return { ...opened, select, choose };
}

test('보낸 사진을 제품에 잇거나 공통으로 돌리고 화면을 새로 연다', async () => {
  const server = startServer();
  server.on(PHOTO, accept);
  const { page, choose, location } = openPhotos();
  await choose('');
  await choose('1');
  await press(page, '[data-pp-att-unlink]');
  expect(server.sentTo(PHOTO).map(({ body }) => body)).toEqual([{ item_index: 1 }, { item_index: null }]);
  expect(location.reload).toHaveBeenCalledTimes(2);
});

test('아직 보내지 않은 사진이 있으면 묻고, 그만두면 고른 것을 되돌린다', async () => {
  const server = startServer();
  filesOf.mockReturnValue([new File(['a'], 'a.jpg')]);
  const { choose, select, confirm } = openPhotos(false);
  await choose('1');
  expect(confirm).toHaveBeenCalledWith('고르고 아직 보내지 않은 사진이 있습니다. 계속하면 다시 골라야 합니다. 계속할까요?');
  expect(select.value).toBe('');
  expect(server.requests).toEqual([]);
});

test('사진 자리를 못 바꾸면 까닭을 보이고 다시 고를 수 있다', async () => {
  startServer().on(PHOTO, () => json({ success: false }, 409));
  const { page, choose, select, location } = openPhotos();
  await choose('0');
  expect(textOf(page, '#ppStatus')).toBe('사진 자리를 바꾸지 못했습니다.');
  expect(select.disabled).toBe(false);
  expect(location.reload).not.toHaveBeenCalled();
});
