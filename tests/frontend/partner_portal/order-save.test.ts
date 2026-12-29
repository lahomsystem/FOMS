import { beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import { collectItems } from '../../../frontend/partner_portal/items/items';
import { bindSave } from '../../../frontend/partner_portal/order_entry/save';
import { commonJobs } from '../../../frontend/partner_portal/upload/photos';
import { need, settled, textOf } from '../support/screen';
import { delayed, json, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

vi.mock('../../../frontend/partner_portal/items/items', () => ({ collectItems: vi.fn() }));
vi.mock('../../../frontend/partner_portal/upload/photos', () => ({ commonJobs: vi.fn() }));

const CREATE = 'POST /orders';
const UPLOAD = 'POST /orders/7/files';
const PUSH = 'POST /orders/7/push';
const ITEM = { product_name: '신발장' };
const file = new File(['도면'], '도면.pdf', { type: 'application/pdf' });
const TEXTS = {
  customer_name: ' 가온 ', customer_phone: '010-0000-0000', address: '강변로 1', measured_on: '2026-03-02', measured_time: '오전',
  requested_construction_date: '2026-03-20', requested_construction_time: '', memo: ' 빠르게 ',
};
const TRIMMED = { ...TEXTS, customer_name: '가온', memo: '빠르게' };

type Collected = ReturnType<typeof collectItems>;
const collected = (over: object = {}): void => {
  vi.mocked(collectItems).mockReturnValue({ items: [ITEM], photoJobs: [{ index: 0, files: [file] }], orphanPhotos: 0, ...over } as unknown as Collected);
};

const created = (data: object = {}): Reply => () => json({ success: true, data: { order_id: 7, stage: 'DRAWING', ...data } });
const accept: Reply = () => json({ success: true, data: {} });

interface Page { form: HTMLFormElement; server: Server; went: string[]; said: string[]; submit(): Promise<void>; button: HTMLButtonElement }

function open({ texts = {}, done = 'yes', radios = true, push = '/orders/0/push' }: { texts?: object; done?: string; radios?: boolean; push?: string } = {}): Page {
  const form = document.createElement('form');
  form.innerHTML = `${Object.entries({ ...TEXTS, ...texts }).map(([name, value]) => `<input name="${name}" value="${value}">`).join('')}
    ${radios ? ['yes', 'no'].map((value) => `<input type="radio" name="measured_done" value="${value}"${value === done ? ' checked' : ''}>`).join('') : ''}
    <div data-pp-items></div><p id="ppStatus"></p><button type="submit"></button>`;
  Object.entries({ create: '/orders', upload: '/orders/0/files', list: '/list', 'channel-push': push }).forEach(([name, url]) => form.setAttribute(`data-${name}-url`, url));
  document.body.append(form);
  const went: string[] = [];
  const said: string[] = [];
  vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { went.push(url); });
  vi.stubGlobal('alert', (text: string) => { said.push(text); });
  const server = startServer();
  server.on(CREATE, created());
  server.on(UPLOAD, accept);
  server.on(PUSH, accept);
  server.on('GET /orders/7/push', () => json({ success: true, data: { failed_note: LATER } }));
  onTestFinished(() => { form.remove(); vi.restoreAllMocks(); });
  bindSave(form);
  const submit = async (): Promise<void> => { form.dispatchEvent(new Event('submit', { cancelable: true })); await settled(); };
  return { form, server, went, said, submit, button: need(form, 'button') };
}

const paths = ({ server }: Page): string[] => server.requests.map(({ method, path }) => `${method} ${path}`);

beforeEach(() => { collected(); vi.mocked(commonJobs).mockReturnValue([[file, 'draft']]); });

test('칸을 다듬어 저장하고, 파일을 올리고, 채널에 알린 뒤 목록으로 간다', async () => {
  const page = open();
  await page.submit();
  expect(paths(page)).toEqual([CREATE, UPLOAD, UPLOAD, PUSH]);
  expect(page.server.sentTo(CREATE)[0]!.body).toEqual({ ...TRIMMED, items: [ITEM], measured_done: true });
  expect(page.server.sentTo(PUSH)[0]!.body).toEqual({ kind: 'measurement' });
  expect([page.went, page.said, page.button.disabled]).toEqual([['/list'], [], true]);
});

const problems: [string, Parameters<typeof open>[0], object, string][] = [
  ['실측 여부', { done: '', texts: { address: '' } }, {}, '실측을 마쳤는지 골라 주세요.'],
  ['고객 이름', { texts: { customer_name: ' ' } }, { items: [] }, '고객 이름 · 연락처 · 현장 주소를 넣어 주세요.'],
  ['연락처', { texts: { customer_phone: '' } }, {}, '고객 이름 · 연락처 · 현장 주소를 넣어 주세요.'],
  ['주소', { texts: { address: '' } }, {}, '고객 이름 · 연락처 · 현장 주소를 넣어 주세요.'],
  ['제품', {}, { items: [], orphanPhotos: 2 }, '제품명을 넣은 제품 항목이 하나 이상 있어야 합니다.'],
  ['사진만 있는 제품', {}, { orphanPhotos: 2 }, '제품명이 없는 항목에 사진이 2개 있습니다. 제품명을 넣거나 사진을 공통으로 옮겨 주세요.'],
];

test.each(problems)('빠뜨린 것이 있으면 보내지 않고 적는다: %s', async (_, given, items, said) => {
  collected(items);
  const page = open(given);
  await page.submit();
  expect([textOf(page.form, '#ppStatus'), paths(page), page.button.disabled]).toEqual([said, [], false]);
  expect(need(page.form, '#ppStatus').classList.contains('pp-status--error')).toBe(true);
});

test('실측 여부를 묻지 않는 화면이면 그 값을 보내지 않는다', async () => {
  const page = open({ radios: false });
  await page.submit();
  expect(page.server.sentTo(CREATE)[0]!.body).toEqual({ ...TRIMMED, items: [ITEM] });
});

test('두 번 눌러도 한 번만 저장한다', async () => {
  const page = open();
  const { reply, send } = delayed();
  page.server.on(CREATE, () => reply);
  await page.submit();
  await page.submit();
  expect([paths(page), page.button.disabled, textOf(page.form, '#ppStatus')]).toEqual([[CREATE], true, '저장하는 중…']);
  send(json({ success: true, data: { order_id: 7, stage: 'DRAWING' } }));
  await settled();
  expect(paths(page).filter((path) => path === CREATE)).toHaveLength(1);
});

test('서버가 거절하면 까닭을 적고 다시 누를 수 있다', async () => {
  const page = open();
  page.server.on(CREATE, () => json({ success: false, error: '실측일을 넣어 주세요.' }, 400));
  await page.submit();
  expect([textOf(page.form, '#ppStatus'), page.button.disabled, page.went]).toEqual(['실측일을 넣어 주세요.', false, []]);
  page.server.on(CREATE, created());
  await page.submit();
  expect(page.went).toEqual(['/list']);
});

const FILES_LEFT = '주문은 저장됐지만 일부 파일을 올리지 못했습니다. 목록에서 주문 #7 을 열어 "실측 사진 더 보내기"로 다시 보내 주세요.\n\n도면.pdf: 너무 큽니다.\n도면.pdf: 너무 큽니다.';
const LATER = '서버가 준 글';

const afterFailedFiles: [string, object, Reply, number, string][] = [
  ['영발이 나감', {}, accept, 1, '영발은 먼저 보냈습니다. 빠진 실측 사진은 다시 올린 뒤 주문 화면에서 "영발 PUSH"를 한 번 더 눌러야 영발방에 보입니다.'],
  ['영발도 못 나감', {}, () => json({ success: false }, 502), 1, LATER],
  ['실측 예정', { stage: 'MEASURE' }, accept, 0, '실측 예정으로 저장했습니다. 실측을 마치면 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.'],
];

test.each(afterFailedFiles)('파일을 못 올려도 영발은 보내고, 알릴 글을 창 하나에 모아 보인 뒤 목록으로 간다: %s', async (_, answer, push, pushes, note) => {
  const page = open();
  page.server.on(CREATE, created(answer));
  page.server.on(UPLOAD, () => json({ success: false, error: '너무 큽니다.' }, 413));
  page.server.on(PUSH, push);
  await page.submit();
  expect(page.server.sentTo(PUSH)).toHaveLength(pushes);
  expect([page.said, page.went]).toEqual([[`${FILES_LEFT}\n\n${note}`], ['/list']]);
});

test('사진이 한 장도 없어도 영발을 보낸다', async () => {
  collected({ photoJobs: [] });
  vi.mocked(commonJobs).mockReturnValue([]);
  const page = open();
  await page.submit();
  expect([paths(page), page.said, page.went]).toEqual([[CREATE, PUSH], [], ['/list']]);
});

const NEXT = '실측을 마치면 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.';
const plans: [string, string, object, string][] = [
  ['아직', 'no', { missing: ['실측일'] }, `실측 예정으로 저장했습니다. ${NEXT}`],
  ['마쳤지만 빠진 것이 있음', 'yes', { missing: ['실측일', '가로'] },
    '실측 예정으로 저장했습니다. 도면을 요청하려면 더 넣어 주세요.\n- 실측일\n- 가로\n\n다 넣은 뒤 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.'],
  ['마쳤고 빠진 것이 없음', 'yes', {}, `실측 예정으로 저장했습니다. ${NEXT}`],
];

test.each(plans)('실측 예정으로 저장되면 알리는 대신 다음 할 일을 말한다: %s', async (_, done, answer, said) => {
  const page = open({ done });
  page.server.on(CREATE, created({ stage: 'MEASURE', ...answer }));
  await page.submit();
  expect([page.said, page.server.sentTo(PUSH).length, page.went]).toEqual([[said], 0, ['/list']]);
});

test('채널에 보내지 못해도 주문은 남고, 서버가 준 글을 보인다', async () => {
  const page = open();
  page.server.on(PUSH, () => json({ success: false, error: '더 넣어 주세요.' }, 409));
  await page.submit();
  expect([page.said, page.went]).toEqual([[LATER], ['/list']]);
});

test('채널 주소가 없으면 조용히 넘어간다', async () => {
  const page = open({ push: '' });
  await page.submit();
  expect([paths(page), page.said, page.went]).toEqual([[CREATE, UPLOAD, UPLOAD], [], ['/list']]);
});
