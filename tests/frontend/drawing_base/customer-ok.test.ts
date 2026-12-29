/** 고객컨펌 완료 창과 [생산으로 넘기기]: 확정과 넘기기를 따로 부탁하고, 거절되면 창에 남는지 본다. */

import { expect, test, vi } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import { type Reply, type Server, cut, delayed, json, startServer } from '../support/server';
import { type Page, close, dialog, fill, load, open, openPage, takeFinished, useBootstrap, write } from './customer-screen';

const CONFIRM = 'POST /api/orders/77/confirm-drawing-receipt';
const APPROVE = 'POST /api/orders/77/quest/approve';
const TIMELINE = '/erp/drawing-workbench/77?tab=timeline';
const DONE = '고객컨펌을 마쳤어요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.';

interface Sheet {
  page: Page;
  server: Server;
  root: HTMLElement;
}

async function okSheet(button: Record<string, string> = {}): Promise<Sheet> {
  const page = await openPage();
  const server = startServer();
  const root = dialog('dwCustomerOkModal');
  fill(root, { 'data-order-id': '77', 'data-mode': 'no_customer' });
  need(root, '[data-ok-scope]').remove();
  server.on(CONFIRM, () => json({ success: true }));
  open(root, button);
  return { page, server, root };
}

async function handover(answer: Reply): Promise<Sheet & { steps: string[]; bar: HTMLButtonElement }> {
  const page = await openPage();
  const server = startServer();
  const root = dialog('dwHandoverModal');
  const steps = useBootstrap();
  const bar = document.createElement('button');
  fill(root, { 'data-order-id': '77' });
  fill(bar, { 'data-customer-approve': '', 'data-order-id': '77' });
  document.body.append(bar);
  server.on(APPROVE, answer);
  return { page, server, root, steps, bar };
}

test('고객컨펌까지만 하고 생산으로 넘기지 않은 채 진행 기록으로 간다', async () => {
  const { page, server, root } = await okSheet({ 'data-customer-ok-mode': 'customer' });
  write(need<HTMLInputElement>(root, '#dw-ok-note'), `  ${'가'.repeat(210)}  `);
  await press(root, '[data-ok-submit]');
  expect(server.requests.map((sent) => sent.body)).toEqual([{ customer_ok: true, customer_ok_note: '가'.repeat(200) }]);
  expect(server.sentTo(APPROVE)).toHaveLength(0);
  expect(page.toasts).toEqual([DONE]);
  expect(page.moves).toEqual([TIMELINE]);
});

test('고객에게 보내지 않고 확정하면 고객이 확인했다고 적지 않는다', async () => {
  const { server, root } = await okSheet();
  await press(root, '[data-ok-submit]');
  expect(server.requests.map((sent) => sent.body)).toEqual([{ customer_ok: false, customer_ok_note: null }]);
});

test('확정이 거절되면 창에 까닭을 적고 다시 누를 수 있다', async () => {
  const { page, server, root } = await okSheet();
  server.on(CONFIRM, () => json({ success: false, message: '이미 바뀌었어요' }, 409));
  await press(root, '[data-ok-submit]');
  expect(textOf(root, '[data-ok-error]')).toBe('확정하지 못했어요 — 이미 바뀌었어요');
  expect(need<HTMLButtonElement>(root, '[data-ok-submit]').disabled).toBe(false);
  expect(root.hasAttribute('data-waiting')).toBe(false);
  expect(page.moves).toEqual([]);
  server.on(CONFIRM, () => cut);
  await press(root, '[data-ok-submit]');
  expect(textOf(root, '[data-ok-error]')).toMatch(/^확정하지 못했어요 — .+/);
});

test('확정을 받아 줄 화면이 있으면 알려 주기만 한다', async () => {
  const { page, root } = await okSheet();
  const taken = takeFinished();
  await press(root, '[data-ok-submit]');
  expect(taken).toEqual([{ orderId: '77', dialog: 'ok', message: DONE }]);
  expect(page.toasts).toEqual([]);
  expect(page.moves).toEqual([]);
});

test('확정을 기다리는 동안 또 눌러도, 엔트리를 두 번 실어도 한 번만 보낸다', async () => {
  const { server, root } = await okSheet();
  const late = delayed();
  server.on(CONFIRM, () => late.reply);
  await load();
  await press(root, '[data-ok-submit]');
  expect(root.getAttribute('data-waiting')).toBe('true');
  need<HTMLButtonElement>(root, '[data-ok-submit]').disabled = false;
  await press(root, '[data-ok-submit]');
  expect(server.sentTo(CONFIRM)).toHaveLength(1);
  late.send(json({ success: true }));
  await settled();
});

test('앞 창의 늦은 거절이 새 창의 잠금을 풀지 않는다', async () => {
  const { server, root } = await okSheet();
  const [first, second] = [delayed(), delayed()];
  const fresh = root.cloneNode(true) as HTMLElement;
  server.on(CONFIRM, () => first.reply);
  await press(root, '[data-ok-submit]');
  root.replaceWith(fresh);
  open(fresh);
  server.on(CONFIRM, () => second.reply);
  await press(fresh, '[data-ok-submit]');
  first.send(json({ success: false }, 409));
  await settled();
  need<HTMLButtonElement>(fresh, '[data-ok-submit]').disabled = false;
  await press(fresh, '[data-ok-submit]');
  expect(server.sentTo(CONFIRM)).toHaveLength(2);
});

test('창을 다시 열면 앞에 적은 메모와 오류를 지운다', async () => {
  const { server, root } = await okSheet();
  server.on(CONFIRM, () => json({ success: false }, 500));
  write(need<HTMLInputElement>(root, '#dw-ok-note'), '메모');
  await press(root, '[data-ok-submit]');
  close(root);
  open(root);
  expect(need<HTMLInputElement>(root, '#dw-ok-note').value).toBe('');
  expect(textOf(root, '[data-ok-error]')).toBe('');
});

test('바의 [생산으로 넘기기]는 확인 창을 열고, 창에서 눌러야 넘긴다', async () => {
  const { page, server, root, steps, bar } = await handover(() => json({ success: true, auto_transitioned: true }));
  bar.click();
  expect(steps).toEqual(['열기 dwHandoverModal']);
  expect(server.requests).toHaveLength(0);
  await press(root, '[data-handover-submit]');
  expect(server.sentTo(APPROVE).map((sent) => sent.body)).toEqual([{ idempotency_key: expect.stringMatching(/.{8,}/) }]);
  expect(page.toasts).toEqual(['생산으로 넘겼어요']);
  expect(page.moves).toEqual([TIMELINE]);
});

test.each([
  ['이미 넘어감', { success: false, code: 'ALREADY_TRANSITIONED' }, 409, '이미 생산으로 넘어갔어요'],
  ['다음 단계', { success: true, next_stage: 'PRODUCTION' }, 200, '생산으로 넘겼어요'],
  ['모두 승인', { success: true, all_approved: true }, 200, '고객 컨펌을 승인했어요'],
  ['남은 팀', { success: true, all_approved: false, missing_teams: ['도면', '영업'] }, 200, '승인 기록됨 · 남은 팀: 도면, 영업'],
  ['팀 이름 없음', { success: true, all_approved: false }, 200, '승인 기록됨 · 남은 팀: -'],
])('넘긴 결과(%s)를 알린다', async (_name, body, status, text) => {
  const { page, root } = await handover(() => json(body, status));
  await press(root, '[data-handover-submit]');
  expect(page.toasts).toEqual([text]);
  expect(page.moves).toEqual([TIMELINE]);
});

test('최종 도면이 덜 올라왔으면 서버 글을 그대로, 다른 거절은 앞말을 붙여 창에 적는다', async () => {
  const { page, server, root } = await handover(() => json({ success: false, code: 'FINAL_DRAWING_PENDING', message: '최종 도면 2장이 남았어요' }, 409));
  await press(root, '[data-handover-submit]');
  expect(textOf(root, '[data-handover-error]')).toBe('최종 도면 2장이 남았어요');
  server.on(APPROVE, () => json({ success: false, message: '권한이 없어요' }, 403));
  await press(root, '[data-handover-submit]');
  expect(textOf(root, '[data-handover-error]')).toBe('생산으로 넘기지 못했어요 — 권한이 없어요');
  expect(need<HTMLButtonElement>(root, '[data-handover-submit]').disabled).toBe(false);
  expect(page.moves).toEqual([]);
});

test('확인 창이 없으면 브라우저 창으로 묻고, 거절되면 알린 뒤 단추를 푼다', async () => {
  const { page, server, root, bar } = await handover(() => json({ success: false, message: '권한이 없어요' }, 403));
  const answers = [false, true, true];
  const alerts: unknown[] = [];
  window.confirm = () => answers.shift() ?? false;
  window.alert = (text) => { alerts.push(text); };
  root.remove();
  await press(document, '[data-customer-approve]');
  expect(server.requests).toHaveLength(0);
  await press(document, '[data-customer-approve]');
  expect(alerts).toEqual(['생산으로 넘기지 못했어요 — 권한이 없어요']);
  expect(bar.disabled).toBe(false);
  server.on(APPROVE, () => json({ success: true, next_stage: 'PRODUCTION' }));
  await press(document, '[data-customer-approve]');
  expect(page.moves).toEqual([TIMELINE]);
});

test('보류 물음 창을 그냥 닫았으면 실패했다고 적지 않고 다시 누를 수 있다', async () => {
  const left = () => json({ success: false, code: 'HOLD_CONFIRM', message: '넘기지 않고 그대로 두었습니다.', left_as_is: true }, 409);
  const ok = await okSheet();
  ok.server.on(CONFIRM, left);
  await press(ok.root, '[data-ok-submit]');
  expect(textOf(ok.root, '[data-ok-error]')).toBe('');
  expect(need<HTMLButtonElement>(ok.root, '[data-ok-submit]').disabled).toBe(false);
  expect(ok.page.moves).toEqual([]);
});

test('생산으로 넘기다 보류 물음 창을 닫아도 실패했다고 적거나 경고창을 띄우지 않는다', async () => {
  const left = () => json({ success: false, code: 'HOLD_CONFIRM', message: '넘기지 않고 그대로 두었습니다.', left_as_is: true }, 409);
  const { page, root, bar } = await handover(left);
  const alerts: unknown[] = [];
  window.confirm = () => true;
  window.alert = (text) => { alerts.push(text); };
  await press(root, '[data-handover-submit]');
  expect(textOf(root, '[data-handover-error]')).toBe('');
  expect(need<HTMLButtonElement>(root, '[data-handover-submit]').disabled).toBe(false);
  root.remove();
  await press(document, '[data-customer-approve]');
  expect([alerts, bar.disabled, page.moves]).toEqual([[], false, []]);
});

test('난수를 못 만드는 브라우저에서도 넘기기에 새 번호를 붙인다', async () => {
  const { server, root } = await handover(() => json({ success: false }, 500));
  vi.spyOn(window.crypto, 'randomUUID').mockImplementation(() => { throw new Error('막힘'); });
  await press(root, '[data-handover-submit]');
  expect(server.sentTo(APPROVE).map((sent) => sent.body)).toEqual([{ idempotency_key: expect.stringMatching(/^dwok-/) }]);
});

test('수정 요청에 더할 값을 묻는 쪽에는 빈 묶음을 준다', async () => {
  await openPage();
  expect(window.fomsDrawingRevisionExtras?.()).toEqual({});
});
