import { expect, onTestFinished, test, vi } from 'vitest';
import { bindApprove, bindJsonForm } from '../../../frontend/partner_portal/order/forms';
import { need, press, settled, textOf } from '../support/screen';
import { cut, delayed, json, startServer } from '../support/server';

const APPROVE = 'POST /orders/7/approve';
const PHONE = 'POST /me/phone';

/** 창에 답하고, 새로 열었는지를 적어 둔다. */
function openPage(html: string, answer = true) {
  const page = document.createElement('main');
  page.innerHTML = html;
  document.body.append(page);
  const reload = vi.fn();
  const confirm = vi.fn(() => answer);
  const alert = vi.fn();
  vi.stubGlobal('confirm', confirm);
  vi.stubGlobal('alert', alert);
  vi.stubGlobal('location', { href: window.location.href, reload });
  onTestFinished(() => { page.remove(); vi.unstubAllGlobals(); });
  return { page, reload, confirm, alert };
}

function openApprove(question = '', answer = true) {
  const opened = openPage(`<div id="ppStatus"></div><button data-pp-approve-url="/orders/7/approve"${question}></button>`, answer);
  bindApprove(need<HTMLButtonElement>(opened.page, 'button'));
  return opened;
}

function openPhone(value: string) {
  const opened = openPage(`<form data-pp-json-url="/me/phone" data-pp-json-key="phone">
    <input name="phone" value="${value}"><button type="submit"></button><span data-pp-status></span></form>`);
  bindJsonForm(need<HTMLFormElement>(opened.page, 'form'));
  return opened;
}

const isOff = (page: HTMLElement) => need<HTMLButtonElement>(page, 'button').disabled;

test('물음에 아니오라고 하면 보내지 않는다', async () => {
  const server = startServer();
  const { page, confirm } = openApprove(' data-pp-approve-confirm="도면을 확인했나요?"', false);
  await press(page, 'button');
  expect(confirm).toHaveBeenCalledWith('도면을 확인했나요?');
  expect(server.requests).toEqual([]);
  expect(isOff(page)).toBe(false);
});

test('보내는 동안 단추를 잠그고, 끝나면 화면을 새로 연다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(APPROVE, () => late.reply);
  const { page, confirm, alert, reload } = openApprove();
  await press(page, 'button');
  expect(confirm).toHaveBeenCalledWith('이 도면대로 제작을 시작할까요? 누르면 되돌릴 수 없습니다.');
  expect(isOff(page)).toBe(true);
  expect(textOf(page, '#ppStatus')).toBe('보내는 중…');
  expect(reload).not.toHaveBeenCalled();
  late.send(json({ success: true, data: null }));
  await settled();
  expect(server.requests[0]!.body).toEqual({ idempotency_key: expect.stringMatching(/^pp-approve-\d+-\w+$/) });
  expect(alert).not.toHaveBeenCalled();
  expect(reload).toHaveBeenCalledTimes(1);
});

test('발주방에 보낸 결과가 있으면 알린다', async () => {
  startServer().on(APPROVE, () => json({ success: true, data: { push_note: '발주방에 보냈습니다.' } }));
  const { page, alert, reload } = openApprove();
  await press(page, 'button');
  expect(alert).toHaveBeenCalledWith('발주방에 보냈습니다.');
  expect(reload).toHaveBeenCalledTimes(1);
});

test('도면 단추가 거절되면 까닭을 보이고 다시 누를 수 있다', async () => {
  startServer().on(APPROVE, () => json({ success: false, error: '이미 요청했습니다.' }, 409));
  const { page, reload } = openApprove();
  await press(page, 'button');
  expect(textOf(page, '#ppStatus')).toBe('이미 요청했습니다.');
  expect(isOff(page)).toBe(false);
  expect(reload).not.toHaveBeenCalled();
});

test('빈칸만 넣으면 보내지 않고 알린다', async () => {
  const server = startServer();
  const { page } = openPhone('  ');
  await press(page, 'button');
  expect(textOf(page, '[data-pp-status]')).toBe('값을 넣어 주세요.');
  expect(need(page, '[data-pp-status]').className).toBe('pp-status--error');
  expect(server.requests).toEqual([]);
});

test('앞뒤 빈칸을 떼어 한 번만 저장하고 화면을 새로 연다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(PHONE, () => late.reply);
  const { page, reload } = openPhone(' 연락처 ');
  await press(page, 'button');
  need(page, 'form').dispatchEvent(new Event('submit', { cancelable: true }));
  expect(textOf(page, '[data-pp-status]')).toBe('저장하는 중…');
  late.send(json({ success: true, data: null }));
  await settled();
  expect(server.sentTo(PHONE).map(({ body }) => body)).toEqual([{ phone: '연락처' }]);
  expect(reload).toHaveBeenCalledTimes(1);
});

test('저장하지 못하면 까닭을 보이고 다시 누를 수 있다', async () => {
  const server = startServer();
  server.on(PHONE, () => json({ success: false, error: '번호를 확인해 주세요.' }, 400));
  const { page, reload } = openPhone('연락처');
  await press(page, 'button');
  expect(textOf(page, '[data-pp-status]')).toBe('번호를 확인해 주세요.');
  server.on(PHONE, () => cut);
  await press(page, 'button');
  expect(need(page, '[data-pp-status]').className).toBe('pp-status--error');
  expect(isOff(page)).toBe(false);
  expect(reload).not.toHaveBeenCalled();
});
