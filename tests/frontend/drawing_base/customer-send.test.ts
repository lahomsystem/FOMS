/** 고객에게 도면 보내기: 링크를 만들어 보내고, 나갔는지 모를 때는 다시 누르지 못하게 하는지 본다. */

import { afterEach, expect, test, vi } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import { type Server, cut, delayed, json, startServer } from '../support/server';
import { type Page, choose, close, dialog, fill, isHidden, load, open, openPage, takeFinished, write } from './customer-screen';

const CREATE = 'POST /api/share/create/77';
const ALIMTALK = 'POST /api/share/send-alimtalk/5';
const REVOKE = 'POST /api/share/revoke/5';
const SAVE = 'PATCH /api/orders/77/structured/fields';
const DONE = '홍길동 고객님께 2차 도면을 보냈어요.';
const UNSURE = '보냈는지 확실하지 않아요 — 잠시 뒤 새로고침해 상태 줄을 확인하세요';
const SHARE = { share_id: 5, token: 'tok', to_phone: '01000000000', sms_text: '도면 보세요\nhttps://example.test/s', url: 'https://example.test/s' };

interface Sheet {
  page: Page;
  server: Server;
  root: HTMLElement;
}

/** 보낸 뒤 1.8초를 기다렸다 새로 읽는 타이머가 다음 시험의 화면을 새로 읽지 않게, 시험이 끝나면 지운다. */
const begin = globalThis.setTimeout;
const begun: ReturnType<typeof setTimeout>[] = [];
globalThis.setTimeout = ((...args: Parameters<typeof setTimeout>) => {
  const timer = begin(...args);
  begun.push(timer);
  return timer;
}) as typeof setTimeout;
afterEach(() => begun.splice(0).forEach((timer) => clearTimeout(timer)));

async function sheet(values: Record<string, string> = {}, button: Record<string, string> = {}): Promise<Sheet> {
  const page = await openPage();
  const server = startServer();
  server.on(CREATE, () => json({ success: true, data: SHARE }));
  server.on(ALIMTALK, () => json({ success: true, data: { sent: true } }));
  server.on(REVOKE, () => json({ success: true }));
  const root = dialog('dwCustomerSendModal');
  prepare(root, values);
  open(root, button);
  return { page, server, root };
}

function prepare(root: Element, values: Record<string, string> = {}): void {
  fill(root, {
    'data-order-id': '77', 'data-round': '2', 'data-round-label': '2차', 'data-customer-name': '홍길동', 'data-structured-updated-at': '시각-1',
    'data-has-phone': 'true', 'data-phone-masked': '010-****-0000', 'data-can-change-phone': 'true', 'data-can-save-phone': 'true',
    'data-sent-this-round': 'false', 'data-doc-label-drawing': '도면', 'data-doc-label-bundle': '도면·계약서', 'data-bundle-both-template': 'true',
    'data-consult-template': 'false', ...values,
  });
}

const submitOf = (root: Element) => need<HTMLButtonElement>(root, '[data-send-submit]');
const send = (root: Element) => press(root, '[data-send-submit]');

function choosePhone(root: Element, phone: string, isSaved = false): void {
  need(root, '[data-send-phone-toggle]').click();
  write(need<HTMLInputElement>(root, '#dw-send-phone'), phone);
  if (isSaved) choose(need<HTMLInputElement>(root, '#dw-send-save-phone'));
}

/** 번호를 저장하는 요청의 `X-If-Match` 를 모은다. 서버 흉내는 머리글을 적어 두지 않는다. */
function watchStamps(): (string | null)[] {
  const stamps: (string | null)[] = [];
  const reply = window.fetch;
  vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'PATCH') stamps.push(new Headers(init.headers).get('X-If-Match'));
    return reply(input, init);
  });
  return stamps;
}

test('링크를 만들어 알림톡을 보내고, 알림을 읽을 틈을 준 뒤 화면을 새로 읽는다', async () => {
  const { page, server, root } = await sheet();
  vi.useFakeTimers({ toFake: ['setTimeout'] });
  submitOf(root).click();
  await vi.advanceTimersByTimeAsync(100);
  expect(server.sentTo(CREATE).map((sent) => sent.body)).toEqual([{ kind: 'drawing' }]);
  expect(server.sentTo(ALIMTALK).map((sent) => sent.body)).toEqual([{ token: 'tok', source_screen: 'drawing_tab' }]);
  expect(textOf(document, '.erp-pro-toast')).toBe(`✓ 알림톡 발송 완료 — ${DONE}`);
  expect(need(document, '.erp-pro-toast').getAttribute('role')).toBe('status');
  await vi.advanceTimersByTimeAsync(1600);
  expect(page.reload).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(200);
  expect(page.reload).toHaveBeenCalledTimes(1);
});

test('고른 것에 따라 보내는 종류와 알림 글이 바뀐다', async () => {
  const { server, root } = await sheet();
  choose(need<HTMLInputElement>(root, '#dw-send-kind-estimate'));
  await send(root);
  expect(server.sentTo(CREATE).map((sent) => sent.body)).toEqual([{ kind: 'estimate' }]);
  expect(textOf(document, '.erp-pro-toast')).toContain('홍길동 고객님께 계약서를 보냈어요.');
});

test('받아 줄 화면이 있으면 알려 주기만 하고 새로 읽지 않는다', async () => {
  const { page, root } = await sheet();
  const taken = takeFinished();
  await send(root);
  close(root);
  expect(taken).toEqual([{ orderId: '77', dialog: 'send', message: DONE }]);
  expect(document.querySelector('.erp-pro-toast')).toBeNull();
  expect(page.reload).not.toHaveBeenCalled();
});

test.each([400, 401, 403, 404, 409, 410, 503])('보내기 전에 막히면(%i) 링크를 거두고 다시 누를 수 있다', async (status) => {
  const { page, server, root } = await sheet();
  server.on(ALIMTALK, () => json({ success: false, error: '아직 못 보내요' }, status));
  await send(root);
  expect(server.sentTo(REVOKE)).toHaveLength(1);
  expect(textOf(root, '[data-send-error]')).toBe('알림톡을 보내지 못했어요 — 아직 못 보내요');
  expect(submitOf(root).disabled).toBe(false);
  close(root);
  expect(page.reload).not.toHaveBeenCalled();
});

test.each([
  ['연결이 끊김', () => cut],
  ['서버 오류', () => json({ success: false, error: '오류' }, 500)],
  ['까닭 없음', () => json({ success: true, data: { sent: false } })],
  ['network', () => json({ success: true, data: { sent: false, error: 'network' } })],
  ['unknown', () => json({ success: true, data: { sent: false, error: 'unknown' } })],
])('나갔는지 모르면(%s) 링크를 두고 단추를 잠그며, 닫을 때 새로 읽는다', async (_name, answer) => {
  const { page, server, root } = await sheet();
  server.on(ALIMTALK, answer);
  await send(root);
  expect(root.textContent).toContain(UNSURE);
  expect(server.sentTo(REVOKE)).toHaveLength(0);
  expect(submitOf(root).disabled).toBe(true);
  await send(root);
  expect(server.sentTo(CREATE)).toHaveLength(1);
  close(root);
  expect(page.reload).toHaveBeenCalledTimes(1);
});

test('문자 회사가 받지 않으면 링크는 두고 다시 누를 수 있으며, 닫을 때 한 번 새로 읽는다', async () => {
  const { page, server, root } = await sheet();
  server.on(ALIMTALK, () => json({ success: true, data: { sent: false, error: '차단된 번호' } }));
  await send(root);
  expect(textOf(root, '[data-send-error]')).toBe('알림톡이 접수되지 않았어요 — 차단된 번호');
  expect(server.sentTo(REVOKE)).toHaveLength(0);
  expect(submitOf(root).disabled).toBe(false);
  close(root);
  close(root);
  expect(page.reload).toHaveBeenCalledTimes(1);
});

test('링크를 만들다 끊기면 잠그고, 거절되면 까닭을 적고 푼다', async () => {
  const { server, root } = await sheet();
  server.on(CREATE, () => json({ success: false, error: '도면이 없어요' }, 400));
  await send(root);
  expect(textOf(root, '[data-send-error]')).toBe('링크를 만들지 못했어요 — 도면이 없어요');
  expect(submitOf(root).disabled).toBe(false);
  server.on(CREATE, () => cut);
  await send(root);
  expect(root.textContent).toContain('링크를 만들었는지 확실하지 않아요 — 닫으면 새로고침해 상태 줄을 확인해요');
  expect(submitOf(root).disabled).toBe(true);
  expect(server.sentTo(ALIMTALK)).toHaveLength(0);
});

test('답을 기다리는 동안 또 눌러도 링크는 하나만 만들고, 창에 기다린다고 적어 둔다', async () => {
  const { server, root } = await sheet();
  const late = delayed();
  server.on(ALIMTALK, () => late.reply);
  await send(root);
  expect(root.getAttribute('data-waiting')).toBe('true');
  await send(root);
  expect(server.sentTo(CREATE)).toHaveLength(1);
  late.send(json({ success: true, data: { sent: true } }));
  await settled();
  expect(root.hasAttribute('data-waiting')).toBe(false);
});

test('엔트리를 두 번 실어도 한 번만 보낸다', async () => {
  const { server, root } = await sheet();
  await load();
  await send(root);
  expect(server.sentTo(CREATE)).toHaveLength(1);
  expect(server.sentTo(ALIMTALK)).toHaveLength(1);
});

test('바꾼 번호로 보내고, 저장을 고르면 주문 번호도 고친다', async () => {
  const { server, root } = await sheet();
  server.on(SAVE, () => json({ success: true, data: {} }));
  expect(isHidden(root, '[data-send-phone-edit]')).toBe(true);
  const stamps = watchStamps();
  choosePhone(root, '01000001234', true);
  expect(isHidden(root, '[data-send-phone-edit]')).toBe(false);
  expect(need(root, '[data-send-phone-toggle]').getAttribute('aria-expanded')).toBe('true');
  await send(root);
  expect(server.sentTo(ALIMTALK).map((sent) => sent.body)).toEqual([{ token: 'tok', source_screen: 'drawing_tab', to_phone: '01000001234' }]);
  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([{ field: 'parties.customer.phone', value: '010-0000-1234' }]);
  expect(stamps).toEqual(['시각-1']);
});

test('번호 저장을 고르지 않으면 주문은 그대로 둔다', async () => {
  const { server, root } = await sheet();
  choosePhone(root, '010-0000-1234');
  await send(root);
  expect(server.sentTo(SAVE)).toHaveLength(0);
  expect(server.sentTo(ALIMTALK)).toHaveLength(1);
});

test('보냈는데 번호 저장만 못 하면 창에 남아 그 까닭을 보여 준다', async () => {
  const { page, server, root } = await sheet();
  server.on(SAVE, () => json({ success: false, error: 'CONFLICT' }, 409));
  choosePhone(root, '01000001234', true);
  await send(root);
  expect(textOf(root, '[data-send-status]')).toMatch(new RegExp(`^${DONE} 주문 번호 저장은 못 했어요 — .+`));
  expect(textOf(root, '[data-send-status]')).not.toContain('CONFLICT');
  expect(document.querySelector('.erp-pro-toast')).toBeNull();
  close(root);
  expect(page.reload).toHaveBeenCalledTimes(1);
});

test('번호가 틀리면 링크를 만들지 않는다', async () => {
  const { server, root } = await sheet();
  choosePhone(root, '123');
  await send(root);
  expect(server.requests).toHaveLength(0);
  expect(textOf(root, '[data-send-error]')).toBe('수신 번호가 올바르지 않습니다');
});

test('주문에 번호가 없으면 단추가 잠기고, 번호를 적으면 풀린다', async () => {
  const { root } = await sheet({ 'data-has-phone': 'false' });
  expect(submitOf(root).disabled).toBe(true);
  expect(isHidden(root, '[data-send-nophone]')).toBe(false);
  choosePhone(root, '01000001234');
  expect(submitOf(root).disabled).toBe(false);
  expect(isHidden(root, '[data-send-nophone]')).toBe(true);
});

test('다시 보내기로 열면 이미 보냈다는 글이 보인다', async () => {
  const { root } = await sheet({ 'data-sent-text': '어제 보냈어요' }, { 'data-customer-send-mode': 'again' });
  expect(isHidden(root, '[data-send-again]')).toBe(false);
  open(root);
  expect(isHidden(root, '[data-send-again]')).toBe(true);
});

test('휴대폰에서 내 폰 문자를 고르면 문자 앱을 열고, 닫을 때 새로 읽는다', async () => {
  const { page, server, root } = await sheet();
  vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: false } as MediaQueryList);
  choose(need<HTMLInputElement>(root, '#dw-send-channel-mine'));
  await send(root);
  expect(page.moves).toHaveLength(1);
  expect(page.moves[0]).toMatch(/^sms:01000000000[?&]body=/);
  expect(decodeURIComponent(page.moves[0] ?? '')).toContain(SHARE.sms_text);
  expect(server.sentTo(ALIMTALK)).toHaveLength(0);
  expect(isHidden(root, '[data-self-sms-box]')).toBe(true);
  close(root);
  expect(page.reload).toHaveBeenCalledTimes(1);
});

test('PC 에서 내 폰 문자를 고르면 창 안에 문자를 보여 주고 복사하게 한다', async () => {
  const { page, root } = await sheet();
  const copied: string[] = [];
  vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: true } as MediaQueryList);
  vi.spyOn(navigator.clipboard, 'writeText').mockImplementation(async (text) => { copied.push(text); });
  choose(need<HTMLInputElement>(root, '#dw-send-channel-mine'));
  await send(root);
  expect(page.moves).toEqual([]);
  expect(isHidden(root, '[data-self-sms-box]')).toBe(false);
  expect(need<HTMLTextAreaElement>(root, '#dw-self-sms-text').value).toBe(SHARE.sms_text);
  expect(need(root, '[data-self-sms-open]').getAttribute('href')).toMatch(/^sms:/);
  await press(root, '[data-self-sms-copy]');
  expect(copied).toEqual([SHARE.sms_text]);
});

test('내 폰 문자인데 받을 번호가 없으면 만든 링크를 거둔다', async () => {
  const { page, server, root } = await sheet();
  server.on(CREATE, () => json({ success: true, data: { ...SHARE, to_phone: '' } }));
  choose(need<HTMLInputElement>(root, '#dw-send-channel-mine'));
  await send(root);
  expect(server.sentTo(REVOKE)).toHaveLength(1);
  expect(page.moves).toEqual([]);
  expect(isHidden(root, '[data-send-error]')).toBe(false);
});

test('창을 새것으로 갈아 끼워도 보내고, 옛 창의 늦은 답이 새 창을 건드리지 않는다', async () => {
  const { server, root } = await sheet();
  const late = delayed();
  const fresh = root.cloneNode(true) as HTMLElement;
  server.on(ALIMTALK, () => late.reply);
  await send(root);
  root.replaceWith(fresh);
  prepare(fresh);
  open(fresh);
  late.send(json({ success: false, error: '늦은 거절' }, 409));
  await settled();
  expect(fresh.textContent).not.toContain('늦은 거절');
  expect(submitOf(fresh).disabled).toBe(false);
  server.on(ALIMTALK, () => json({ success: true, data: { sent: true } }));
  await send(fresh);
  expect(server.sentTo(CREATE)).toHaveLength(2);
});

test('회사 문자를 고르는 칸이 있으면 알림톡 대신 문자 주소로 보낸다', async () => {
  const { server, root } = await sheet();
  server.on('POST /api/share/send-sms/5', () => json({ success: true, data: { sent: true } }));
  need(root, '#dw-send-channel-mine').insertAdjacentHTML('afterend', '<input type="radio" name="dw-send-channel" value="company" id="company">');
  choose(need<HTMLInputElement>(root, '#company'));
  await send(root);
  expect(server.sentTo('POST /api/share/send-sms/5').map((sent) => sent.body)).toEqual([{ token: 'tok', source_screen: 'drawing_tab' }]);
  expect(server.sentTo(ALIMTALK)).toHaveLength(0);
});
