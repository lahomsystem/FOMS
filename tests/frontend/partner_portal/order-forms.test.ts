import { expect, onTestFinished, test, vi } from 'vitest';
import { bindApprove, bindJsonForm, bindMoreFiles, bindPostForm } from '../../../frontend/partner_portal/order/forms';
import { need, press, settled, textOf } from '../support/screen';
import { cut, delayed, json, startServer } from '../support/server';

const APPROVE = 'POST /orders/7/approve';
const PHONE = 'POST /me/phone';
const FILES = 'POST /orders/7/files';
const REVISE = 'POST /orders/7/revise';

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

/** 파일을 고르는 칸. 진짜 창을 띄울 수 없어 고른 파일을 바로 넣는다. */
function pick(form: HTMLElement, ...names: string[]): void {
  const files = names.map((name) => new File([name], name));
  Object.defineProperty(need(form, 'input'), 'files', { value: files });
}

function openFiles() {
  const opened = openPage(`<div id="ppStatus"></div><form data-upload-url="/orders/7/files">
    <input type="file" name="photos" multiple><button type="submit"></button></form>`);
  bindMoreFiles(need<HTMLFormElement>(opened.page, 'form'));
  return opened;
}

test('파일을 더 보내면 끝난 뒤 화면을 새로 연다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(FILES, () => late.reply);
  const { page, reload } = openFiles();
  pick(page, 'a.pdf');
  await press(page, 'button');
  need(page, 'form').dispatchEvent(new Event('submit', { cancelable: true }));
  expect(isOff(page)).toBe(true);
  late.send(json({ success: true, data: null }));
  await settled();
  expect(server.sentTo(FILES)).toHaveLength(1);
  expect(reload).toHaveBeenCalledTimes(1);
});

test('보내지 못한 파일은 까닭을 한 줄로 이어 보이고 화면을 그대로 둔다', async () => {
  startServer().on(FILES, () => json({ success: false, error: '너무 큽니다.' }, 413));
  const { page, reload } = openFiles();
  pick(page, 'a.pdf', 'b.pdf');
  await press(page, 'button');
  await settled();
  expect(textOf(page, '#ppStatus')).toBe('a.pdf: 너무 큽니다. / b.pdf: 너무 큽니다.');
  expect(isOff(page)).toBe(false);
  expect(reload).not.toHaveBeenCalled();
});

function openRevise(memo: string, { answer = true, question = '' } = {}) {
  const opened = openPage(`<form data-pp-post-url="/orders/7/revise"${question}><textarea name="memo">${memo}</textarea>
    <button type="submit"></button><span data-pp-status></span></form>`, answer);
  bindPostForm(need<HTMLFormElement>(opened.page, 'form'));
  return opened;
}

test('수정 요청에 내용이 없거나 보내지 않겠다고 하면 보내지 않는다', async () => {
  const server = startServer();
  const empty = openRevise('  ');
  await press(empty.page, 'button');
  expect(textOf(empty.page, '[data-pp-status]')).toBe('내용을 적어 주세요.');
  expect(empty.confirm).not.toHaveBeenCalled();
  const no = openRevise('폭을 줄여 주세요', { answer: false, question: ' data-pp-confirm="수정을 요청할까요?"' });
  await press(no.page, 'button');
  expect(no.confirm).toHaveBeenCalledWith('수정을 요청할까요?');
  expect(server.requests).toEqual([]);
});

test('수정 요청을 한 번만 보내고, 사진을 못 올렸으면 알린 뒤 화면을 새로 연다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(REVISE, () => late.reply);
  const { page, confirm, alert, reload } = openRevise('폭을 줄여 주세요');
  const reply = window.fetch;
  const sent: FormData[] = [];
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => { sent.push(init.body as FormData); return reply(url, init); });
  await press(page, 'button');
  await settled();
  need(page, 'form').dispatchEvent(new Event('submit', { cancelable: true }));
  expect(confirm.mock.calls).toEqual([['보낼까요?']]);
  expect(textOf(page, '[data-pp-status]')).toBe('보내는 중…');
  late.send(json({ success: true, data: { photo_error: '너무 큽니다.' } }));
  await settled();
  expect(sent.map((body) => [body.get('memo'), body.get('idempotency_key')])).toEqual([['폭을 줄여 주세요', expect.stringMatching(/^pp-\d+-\w+$/)]]);
  expect(alert).toHaveBeenCalledWith('접수는 됐지만 사진을 올리지 못했습니다: 너무 큽니다.');
  expect(reload).toHaveBeenCalledTimes(1);
});

test('수정 요청이 거절되면 까닭을 보이고 다시 누를 수 있다', async () => {
  startServer().on(REVISE, () => json({ success: false }, 500));
  const { page, reload } = openRevise('폭을 줄여 주세요');
  await press(page, 'button');
  await settled();
  expect(textOf(page, '[data-pp-status]')).toBe('보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
  expect(isOff(page)).toBe(false);
  expect(reload).not.toHaveBeenCalled();
});
