import { expect, onTestFinished, test, vi } from 'vitest';
import { bindReceivePick } from '../../../frontend/partner_portal/order/receive-pick';
import { need, press, textOf } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Server } from '../support/server';

const URL_PATH = '/api/partner/orders/7/drawings/receive';
const RECEIVE = `POST ${URL_PATH}`;
const BUTTON = '[data-pp-receive-url]';
const TAIL = '도면을 확인했다고 저희에게 알릴까요? 고객 확인 단계로 넘어갑니다.';

interface Screen { box: HTMLElement; server: Server; asked: string[]; reload: ReturnType<typeof vi.spyOn> }

function openScreen(yes = true): Screen {
  const box = document.createElement('div');
  const rows = ['가', '나', '다'].map((key, index) => `<input type="checkbox" value="${key}" data-pp-pick-no="${index + 1}" checked>`);
  box.innerHTML = `<div data-pp-receive-pick>${rows.join('')}</div><button data-pp-receive-url="${URL_PATH}"><i>확인</i></button><p id="ppStatus"></p>`;
  document.body.append(box);
  const asked: string[] = [];
  vi.stubGlobal('confirm', (text: string) => { asked.push(text); return yes; });
  const server = startServer();
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
  bindReceivePick();
  onTestFinished(() => { box.remove(); vi.restoreAllMocks(); });
  return { box, server, asked, reload };
}

function uncheck(box: HTMLElement, ...keys: string[]): void {
  keys.forEach((key) => { need<HTMLInputElement>(box, `[value="${key}"]`).checked = false; });
}

test('고른 도면만 보내고 빠지는 도면을 먼저 물어본다', async () => {
  const { box, server, asked, reload } = openScreen();
  server.on(RECEIVE, () => json({ success: true }));
  uncheck(box, '나');
  await press(box, `${BUTTON} i`);
  expect(asked).toEqual([`1번, 3번 도면만 진행합니다. 2번 도면은 빠지고 만들지 않습니다.\n\n${TAIL}`]);
  expect(server.requests.map(({ body }) => body)).toEqual([{ final_drawing_keys: ['가', '다'] }]);
  expect(reload).toHaveBeenCalledTimes(1);
});

test('모두 골랐으면 빠지는 도면 이야기를 하지 않고 아니라고 하면 보내지 않는다', async () => {
  const { box, server, asked } = openScreen(false);
  await press(box, BUTTON);
  expect(asked).toEqual([TAIL]);
  expect(server.requests).toEqual([]);
  expect(need<HTMLButtonElement>(box, BUTTON).disabled).toBe(false);
});

test('하나도 고르지 않으면 묻지 않고 골라 달라고 알린다', async () => {
  const { box, server, asked } = openScreen();
  uncheck(box, '가', '나', '다');
  await press(box, BUTTON);
  expect(textOf(box, '#ppStatus')).toBe('진행할 도면을 하나 이상 골라 주세요.');
  expect(need(box, '#ppStatus').classList.contains('pp-status--error')).toBe(true);
  expect(asked).toEqual([]);
  expect(server.requests).toEqual([]);
});

test('거절당하거나 연결이 끊기면 까닭을 보이고 단추를 되살린다', async () => {
  const { box, server, reload } = openScreen();
  const cases = [
    [json({ success: false, error: '이미 확인한 도면입니다.' }, 409), '이미 확인한 도면입니다.'],
    [page(502), '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.'],
    [cut, 'Failed to fetch'],
  ] as const;
  for (const [answer, text] of cases) {
    server.on(RECEIVE, () => answer);
    await press(box, BUTTON);
    expect(textOf(box, '#ppStatus')).toBe(text);
    expect(need<HTMLButtonElement>(box, BUTTON).disabled).toBe(false);
  }
  expect(reload).not.toHaveBeenCalled();
});

test('두 번 묶어도 한 번만 보내고 잠긴 단추와 다른 자리는 무시한다', async () => {
  const { box, server } = openScreen();
  bindReceivePick();
  server.on(RECEIVE, () => json({ success: true }));
  await press(box, '#ppStatus');
  await press(box, BUTTON);
  need(box, `${BUTTON} i`).dispatchEvent(new MouseEvent('click', { bubbles: true }));
  expect(need<HTMLButtonElement>(box, BUTTON).disabled).toBe(true);
  expect(server.requests).toHaveLength(1);
});
