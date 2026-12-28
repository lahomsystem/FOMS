import { expect, onTestFinished, test, vi } from 'vitest';
import template from '../../../templates/partner_portal/partials/order_delete.html?raw';
import { bindDelete } from '../../../frontend/partner_portal/order/delete';
import { need, plainHtml, press, settled, textOf } from '../support/screen';
import { cut, delayed, json, page as notJson, startServer } from '../support/server';
import type { Reply } from '../support/server';

const DELETE = 'POST /orders/7/delete';
const FAILED = '지우지 못했습니다. 인터넷 연결을 확인하고 다시 시도해 주세요.';
const [OPEN, CANCEL, GO, STATUS, REASON] = ['[data-pp-delete-open]', '[data-pp-delete-cancel]', '[data-pp-delete-go]', '[data-pp-delete-status]', '#ppDeleteReason'];

function open() {
  const page = document.createElement('main');
  page.innerHTML = plainHtml(template);
  document.body.append(page);
  const root = need(page, '[data-pp-delete]');
  root.setAttribute('data-url', '/orders/7/delete');
  const location = { href: '/orders/7' };
  vi.stubGlobal('location', location);
  onTestFinished(() => { page.remove(); vi.unstubAllGlobals(); });
  bindDelete(root);
  return { page, location, reason: need<HTMLInputElement>(page, REASON), form: need(page, '[data-pp-delete-form]') };
}

test('이유 칸을 펼치고, 그만두면 적은 것을 비우고 접는다', async () => {
  const { page, form, reason } = open();
  expect(form.hidden).toBe(true);
  await press(page, OPEN);
  expect(form.hidden).toBe(false);
  expect(document.activeElement).toBe(reason);
  await press(page, GO);
  reason.value = '잘못 넣음';
  await press(page, CANCEL);
  expect([form.hidden, reason.value, textOf(page, STATUS)]).toEqual([true, '', '']);
});

test('이유가 빈칸뿐이면 지우지 않고 알린다', async () => {
  const server = startServer();
  const { page, reason } = open();
  await press(page, OPEN);
  reason.value = '  ';
  reason.blur();
  await press(page, GO);
  expect(textOf(page, STATUS)).toBe('지우는 이유를 한 줄 적어 주세요.');
  expect(document.activeElement).toBe(reason);
  expect(server.requests).toEqual([]);
});

test.each([
  ['서버가 알려 준 주소로', { redirect: '/partner?view=orders' }, '/partner?view=orders'],
  ['주소가 없으면 홈으로', null, '/partner'],
])('지우면 %s 간다', async (_, data, next) => {
  const server = startServer();
  const late = delayed();
  server.on(DELETE, () => late.reply);
  const { page, location, reason } = open();
  reason.value = ' 잘못 넣음 ';
  await press(page, GO);
  expect(need<HTMLButtonElement>(page, GO).disabled).toBe(true);
  late.send(json({ success: true, data }));
  await settled();
  expect(server.sentTo(DELETE).map(({ body }) => body)).toEqual([{ reason: '잘못 넣음' }]);
  expect(textOf(page, STATUS)).toBe('지웠습니다. 목록으로 갑니다.');
  expect(location.href).toBe(next);
});

const refusals: [string, Reply, string][] = [
  ['까닭을 적은 거절', () => json({ success: false, error: '이미 제작 중입니다.' }, 409), '이미 제작 중입니다.'],
  ['까닭 없는 거절', () => json({ success: false }, 500), FAILED],
  ['JSON 이 아닌 답', () => notJson(502), FAILED],
  ['인터넷이 끊김', () => cut, FAILED],
];

test.each(refusals)('지우지 못하면(%s) 알리고 다시 누를 수 있다', async (_, reply, words) => {
  startServer().on(DELETE, reply);
  const { page, location, reason } = open();
  reason.value = '잘못 넣음';
  await press(page, GO);
  expect(textOf(page, STATUS)).toBe(words);
  expect(need<HTMLButtonElement>(page, GO).disabled).toBe(false);
  expect(location.href).toBe('/orders/7');
});
