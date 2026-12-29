import { expect, onTestFinished, test, vi } from 'vitest';
import { afterCreate, bindChannelPush } from '../../../frontend/partner_portal/order/channel-push';
import { need, press, settled, textOf } from '../support/screen';
import { cut, delayed, json, startServer } from '../support/server';

const PUSH = 'POST /orders/7/push';
const PREVIEW = 'GET /orders/7/push';
const REQUEST = 'POST /orders/7/request';
const [MEASURE, DRAWING, CONVERT, ASK] = ['[data-pp-push="measurement"]', '[data-pp-push="drawing"]', '[data-pp-push-preview]', '[data-pp-request-drawing]'];
const [STATUS, NOTE] = ['[data-pp-push-status]', '[data-pp-push-note]'];
const STATE = { measurement: { pushed: true, sent_label: '3시', open: true }, drawing: { open: false, reason: '승인 뒤에 열립니다.' } };

function open({ pushed = '0', confirm = true, prompt = null as string | null } = {}) {
  const page = document.createElement('main');
  page.innerHTML = `<div data-pp-channel-push data-pp-push-url="/orders/7/push" data-pp-request-url="/orders/7/request">
    <button data-pp-push="measurement" data-pp-pushed="${pushed}"></button><button data-pp-push="drawing" data-pp-pushed="0"></button>
    <button data-pp-push-preview></button><button data-pp-request-drawing></button>
    <p data-pp-push-note>처음 글</p><textarea data-pp-push-text></textarea><p data-pp-push-status></p></div>`;
  document.body.append(page);
  const windows = { confirm: vi.fn(() => confirm), prompt: vi.fn(() => prompt), alert: vi.fn() };
  const reload = vi.fn();
  Object.entries(windows).forEach(([name, value]) => vi.stubGlobal(name, value));
  vi.stubGlobal('location', { reload });
  onTestFinished(() => { page.remove(); vi.unstubAllGlobals(); });
  bindChannelPush();
  return { page, reload, ...windows };
}

const isOff = (page: HTMLElement, selector: string) => need<HTMLButtonElement>(page, selector).disabled;

test('변환을 누르면 보낼 글과 지금 상태를 보인다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(PREVIEW, () => late.reply);
  const { page } = open();
  await press(page, CONVERT);
  expect(textOf(page, STATUS)).toBe('글을 만드는 중…');
  late.send(json({ success: true, data: { text: '보낼 글', state: STATE } }));
  await settled();
  expect(need<HTMLTextAreaElement>(page, 'textarea').value).toBe('보낼 글');
  expect(textOf(page, NOTE)).toBe('영발 보냄 3시 · 발주 승인 뒤');
  expect([isOff(page, MEASURE), need(page, MEASURE).dataset.ppPushed]).toEqual([false, '1']);
  expect([isOff(page, DRAWING), need(page, DRAWING).title]).toEqual([true, '승인 뒤에 열립니다.']);
  expect(textOf(page, STATUS)).toBe('');
});

test('아직 안 보낸 상태와 아직 열리지 않은 상태를 다르게 적는다', async () => {
  startServer().on(PREVIEW, () => json({ success: true, data: { state: { drawing: { open: true } } } }));
  const { page } = open();
  await press(page, CONVERT);
  expect(textOf(page, NOTE)).toBe('영발 도면 요청 뒤 · 발주 아직 안 보냄');
});

test('처음 보낼 때는 묻고 보내며, 보내는 동안 다른 단추도 듣지 않는다', async () => {
  const server = startServer();
  const late = delayed();
  server.on(PUSH, () => late.reply);
  const { page, confirm } = open();
  await press(page, MEASURE);
  await press(page, DRAWING);
  expect(confirm.mock.calls).toEqual([['본사 영발방으로 보낼까요?']]);
  expect([textOf(page, STATUS), isOff(page, MEASURE)]).toEqual(['보내는 중…', true]);
  late.send(json({ success: true, data: { state: STATE } }));
  await settled();
  expect(server.requests.map(({ body }) => body)).toEqual([{ kind: 'measurement' }]);
  expect(textOf(page, STATUS)).toBe('영발방에 보냈습니다.');
  expect([isOff(page, MEASURE), isOff(page, DRAWING)]).toEqual([false, true]);
});

test('보내지 않겠다고 하면 누르기 전으로 돌아간다', async () => {
  const server = startServer();
  const { page } = open({ confirm: false });
  await press(page, DRAWING);
  expect([textOf(page, STATUS), isOff(page, DRAWING), textOf(page, NOTE)]).toEqual(['', false, '처음 글']);
  expect(server.requests).toEqual([]);
});

test('다시 보낼 때는 바뀐 내용을 적어 보낸다', async () => {
  const server = startServer();
  server.on(PUSH, () => json({ success: true, data: { state: STATE } }));
  const { page, prompt, confirm } = open({ pushed: '1', prompt: ' 폭을 고침 ' });
  await press(page, MEASURE);
  expect(prompt).toHaveBeenCalledWith('영발방에 다시 보냅니다. 무엇이 바뀌었는지 적어 주세요.');
  expect(confirm).not.toHaveBeenCalled();
  expect(server.requests[0]!.body).toEqual({ kind: 'measurement', change_note: '폭을 고침' });
});

test.each([[null, ''], ['  ', '바뀐 내용을 적어야 다시 보낼 수 있습니다.']])('바뀐 내용을 적지 않으면(%s) 다시 보내지 않는다', async (prompt, words) => {
  const server = startServer();
  const { page } = open({ pushed: '1', prompt });
  await press(page, MEASURE);
  expect([textOf(page, STATUS), isOff(page, MEASURE)]).toEqual([words, false]);
  expect(server.requests).toEqual([]);
});

test('거절되면 더 넣어야 할 것까지 까닭에 보인다', async () => {
  startServer().on(PUSH, () => json({ success: false, error: '아직 보낼 수 없습니다.', data: { missing: ['현장 주소', '실측일'] } }, 409));
  const { page } = open();
  await press(page, MEASURE);
  expect(need(page, STATUS).textContent).toBe('아직 보낼 수 없습니다.\n- 현장 주소\n- 실측일');
  expect(need(page, STATUS).className).toBe('pp-status--error');
  expect(isOff(page, MEASURE)).toBe(false);
});

test('도면을 요청하면 보낸 결과를 알리고 화면을 새로 연다', async () => {
  const server = startServer();
  server.on(REQUEST, () => json({ success: true, data: { push_note: '영발방에 보냈습니다.' } }));
  const { page, alert, reload } = open();
  await press(page, ASK);
  expect(server.requests[0]!.body).toEqual({});
  expect(alert).toHaveBeenCalledWith('도면을 요청했습니다.\n영발방에 보냈습니다.');
  expect(reload).toHaveBeenCalledTimes(1);
});

test('도면 요청이 거절되면 까닭을 알리고 다시 누를 수 있다', async () => {
  startServer().on(REQUEST, () => json({ success: false, data: { missing: ['실측일'] } }, 409));
  const { page, alert, reload } = open();
  await press(page, ASK);
  expect(alert).toHaveBeenCalledWith('보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.\n- 실측일');
  expect(isOff(page, ASK)).toBe(false);
  expect(reload).not.toHaveBeenCalled();
});

test('실측을 마치지 않았다고 하면 도면을 요청하지 않는다', async () => {
  const server = startServer();
  const { page, confirm } = open({ confirm: false });
  await press(page, ASK);
  expect(confirm).toHaveBeenCalledWith('실측을 마쳤나요? 도면 단계로 넘기고 본사 영발방으로 보냅니다.');
  expect(server.requests).toEqual([]);
});

test('새 주문이 도면 단계면 묻지 않고 영발방으로 한 번 보낸다', async () => {
  const server = startServer();
  server.on(PUSH, () => json({ success: true, data: null }));
  const { confirm, alert } = open();
  expect(await afterCreate('/orders/7/push', { order_id: 7, stage: 'DRAWING' }, true)).toBe('');
  expect(await afterCreate('', { order_id: 7, stage: 'DRAWING' }, true)).toBe('');
  expect(server.requests.map(({ body }) => body)).toEqual([{ kind: 'measurement' }]);
  expect(confirm).not.toHaveBeenCalled();
  expect(alert).not.toHaveBeenCalled();
});

test('사진이 덜 올라갔으면 영발은 보내고, 사진을 올린 뒤 다시 보내라고 알린다', async () => {
  const server = startServer();
  server.on(PUSH, () => json({ success: true, data: null }));
  expect(await afterCreate('/orders/7/push', { order_id: 7, stage: 'DRAWING' }, true, true)).toBe('영발은 먼저 보냈습니다. 빠진 실측 사진은 다시 올린 뒤 주문 화면에서 "영발 PUSH"를 한 번 더 눌러야 영발방에 보입니다.');
  expect(server.sentTo(PUSH)).toHaveLength(1);
});

test.each([['거절', () => json({ success: false, error: '방이 없습니다.' }, 500)], ['끊김', () => cut]])('새 주문을 영발방에 못 보내면(%s) 어떻게 됐는지 서버에 물어 그 글을 알린다', async (_, reply) => {
  const server = startServer();
  server.on(PUSH, reply);
  server.on(PREVIEW, () => json({ success: true, data: { failed_note: '서버가 준 글' } }));
  expect(await afterCreate('/orders/7/push', { order_id: 7, stage: 'DRAWING' }, true, true)).toBe('서버가 준 글');
  server.on(PREVIEW, () => cut);
  expect(await afterCreate('/orders/7/push', { order_id: 7, stage: 'DRAWING' }, true)).toBe('영발이 나갔는지 확인하지 못했습니다. 본사에 영발을 받았는지 물어봐 주세요.\n안 나갔으면 주문 화면에서 "영발 PUSH"를 눌러 주세요.');
});

test.each([
  ['실측을 마쳤다고 했는데 빠진 것이 있으면 그 목록을', true, '실측 예정으로 저장했습니다. 도면을 요청하려면 더 넣어 주세요.\n- 실측일\n\n다 넣은 뒤 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.'],
  ['실측 전이면 다음 할 일을', false, '실측 예정으로 저장했습니다. 실측을 마치면 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.'],
])('새 주문이 실측 예정이면 보내지 않고, %s 알린다', async (_, isMeasured, words) => {
  const server = startServer();
  expect(await afterCreate('/orders/7/push', { order_id: 7, stage: 'MEASURE', missing: ['실측일'] }, isMeasured, true)).toBe(words);
  expect(server.requests).toEqual([]);
});
