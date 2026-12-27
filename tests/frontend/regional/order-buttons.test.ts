/** 완료 단추와 도면 단계로 넘기는 단추가 옛 스크립트와 같은 것을 묻고, 같은 요청을 보내고, 같은 글을 보이는지 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';
import { startOrderButtons } from '../../../frontend/regional/order-buttons';

const FLAGS = ['__FOMS_COMPLETE_ORDER_BTN_BOUND', '__FOMS_DRAWING_TRANSFER_BTN_BOUND'];
const OLD = ['complete-order', 'drawing-transfer']
  .map((name) => readFileSync(`static/js/measurement/${name}-btn.js`, 'utf8').replace(/\r\n/g, '\n'));
const FIELD = 'POST /api/update_order_field';
const CS = 'POST /api/orders/7/cs/complete';
const APPROVE = 'POST /api/orders/7/quest/approve';

const button = (kind: string, attributes: string): string =>
  `<button type="button" class="js-${kind}" ${attributes}><i>누름</i></button>`;
const COMPLETE = button('complete-order', 'data-order-id="7"');
const DRAWING = button('drawing-transfer', 'data-order-id="7" data-confirm="넘길까요?"');

type Retry = (request: object) => Promise<unknown>;
interface Case { html: string; replies?: Record<string, Reply>; agree?: boolean; retry?: Retry }

afterEach(() => {
  FLAGS.forEach((flag) => Reflect.deleteProperty(globalThis, flag));
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.replaceChildren();
});

function startOld(signal: AbortSignal): void {
  FLAGS.forEach((flag) => Reflect.deleteProperty(globalThis, flag));
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener')
    .mockImplementation((kind: string, act: unknown) => listen(kind, act as EventListener, { signal }));
  OLD.forEach((script) => { (0, eval)(script); });
  spy.mockRestore();
  FLAGS.forEach((flag) => Reflect.deleteProperty(globalThis, flag));
}

const settle = (): Promise<void> => new Promise((done) => { setTimeout(done, 0); });

/** 단추 안의 그림을 한 번 누르고, 일어난 일을 차례대로 적는다. */
async function press(start: (signal: AbortSignal) => void, { html, replies = {}, agree = true, retry }: Case): Promise<unknown> {
  const happened: unknown[] = [];
  document.body.innerHTML = html;
  const server: Server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  vi.stubGlobal('confirm', (text: string) => { happened.push(['물음', text]); return agree; });
  vi.stubGlobal('alert', (text: string) => happened.push(['알림', text]));
  vi.stubGlobal('FomsAdminOverride', retry && { retry: (request: object) => { happened.push(['다시', request]); return retry(request); } });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { happened.push('새로 읽기'); });
  const leaving = new AbortController();
  start(leaving.signal);
  need(document, 'i').click();
  const waiting = need<HTMLButtonElement>(document, 'button').disabled;
  await settle();
  leaving.abort();
  return structuredClone({ happened, sent: server.requests, waiting, after: need<HTMLButtonElement>(document, 'button').disabled });
}

async function sameAsOld(given: Case): Promise<string> {
  const old = await press(startOld, given);
  const now = await press(startOrderButtons, given);
  expect(now).toEqual(old);
  return JSON.stringify(now);
}

const yes = (): ReturnType<typeof json> => json({ success: true });

describe('완료 단추', () => {
  it('묻고 나서 완료로 바꾸고 새로 읽는다', async () => {
    const seen = await sameAsOld({ html: COMPLETE, replies: { [FIELD]: yes } });
    expect(seen).toContain('주문 #7을(를) 완료 처리할까요?');
    expect(seen).toContain('"new_value":"COMPLETED"');
    expect(seen).toContain('새로 읽기');
  });

  it('단추에 적힌 칸과 값과 물음을 쓴다', async () => {
    const html = button('complete-order', 'data-order-id="7" data-field="as_completed_date" data-value="2030-01-05" data-confirm="AS 를 끝낼까요?"');
    const seen = await sameAsOld({ html, replies: { [FIELD]: yes } });
    expect(seen).toContain('"field_name":"as_completed_date","new_value":"2030-01-05"');
    expect(seen).toContain('AS 를 끝낼까요?');
  });

  it('본공정 주문은 전용 주소로 보낸다', async () => {
    const html = button('complete-order', 'data-order-id="7" data-complete-endpoint="cs_complete"');
    expect(await sameAsOld({ html, replies: { [CS]: yes } })).toContain('/api/orders/7/cs/complete');
  });

  it('그만두거나 주문 번호가 없으면 보내지 않는다', async () => {
    expect(await sameAsOld({ html: COMPLETE, agree: false })).toContain('"sent":[]');
    expect(await sameAsOld({ html: button('complete-order', '') })).toContain('"happened":[]');
  });

  it.each<[string, Reply, string]>([
    ['까닭', () => json({ success: false, message: '아직 못 해요', error: '둘째' }, 409), '아직 못 해요'],
    ['둘째 칸의 까닭', () => json({ success: false, error: '둘째' }, 409), '둘째'],
    ['까닭 없음', () => json({ success: false }, 409), '완료 처리에 실패했습니다.'],
    ['JSON 이 아닌 답', () => page(500), '완료 처리에 실패했습니다.'],
    ['끊김', () => cut, '서버 통신 중 오류가 발생했습니다.'],
  ])('거절당하면 알리고 다시 누를 수 있게 한다: %s', async (_name, reply, text) => {
    const seen = await sameAsOld({ html: COMPLETE, replies: { [FIELD]: reply } });
    expect(seen).toContain(text);
    expect(seen).toContain('"after":false');
  });
});

describe('도면 단계로 넘기는 단추', () => {
  it('넘어갔으면 새로 읽는다', async () => {
    const seen = await sameAsOld({ html: DRAWING, replies: { [APPROVE]: () => json({ success: true, auto_transitioned: true }) } });
    expect(seen).toContain('"happened":[["물음","넘길까요?"],"새로 읽기"]');
  });

  it('승인만 되고 단계가 그대로면 알리고 새로 읽는다', async () => {
    expect(await sameAsOld({ html: DRAWING, replies: { [APPROVE]: yes } })).toContain('단계가 넘어가지 않았습니다');
  });

  it('물음이 없으면 바로 보내고, 그만두거나 번호가 없으면 보내지 않는다', async () => {
    const html = button('drawing-transfer', 'data-order-id="7"');
    expect(await sameAsOld({ html, replies: { [APPROVE]: yes } })).not.toContain('물음');
    expect(await sameAsOld({ html: DRAWING, agree: false })).toContain('"sent":[]');
    expect(await sameAsOld({ html: button('drawing-transfer', '') })).toContain('"happened":[]');
  });

  it.each<[string, Reply, string]>([
    ['까닭과 번호', () => json({ success: false, message: '도면 담당이 없어요', code: 'QUEST_INCOMPLETE' }, 409), '도면 담당이 없어요 (QUEST_INCOMPLETE)'],
    ['둘째 칸의 까닭', () => json({ success: false, error: '둘째' }, 409), '둘째'],
    ['까닭 없음', () => json({ success: false }, 409), '도면 전달 실패'],
    ['로그인 풀림', () => page(401), '로그인이 만료되었습니다'],
    ['권한 없음', () => page(403), '로그인이 만료되었습니다'],
    ['서버 오류 화면', () => page(500), '서버 응답을 읽을 수 없습니다 (HTTP 500)'],
    ['끊김', () => cut, 'Failed to fetch'],
  ])('거절당하면 알리고 다시 누를 수 있게 한다: %s', async (_name, reply, text) => {
    const seen = await sameAsOld({ html: DRAWING, replies: { [APPROVE]: reply } });
    expect(seen).toContain(text);
    expect(seen).toContain('"after":false');
  });

  it('로그인 화면으로 옮겨진 답도 로그인이 풀린 것으로 본다', async () => {
    const moved: Reply = () => () => Object.defineProperty(page(200)(), 'redirected', { value: true });
    expect(await sameAsOld({ html: DRAWING, replies: { [APPROVE]: moved } })).toContain('로그인이 만료되었습니다');
  });
});

describe('관리자가 까닭을 적고 다시 보내기', () => {
  const refused: Reply = () => json({ success: false, message: '막힘', code: 'STAGE_CONFLICT' }, 409);
  const both = [[COMPLETE, FIELD], [DRAWING, APPROVE]] as const;

  it.each(both)('다시 보내 됐으면 새로 읽는다 %#', async (html, route) => {
    const retry: Retry = async () => ({ ok: true, data: { success: true, auto_transitioned: true } });
    const seen = await sameAsOld({ html, replies: { [route]: refused }, retry });
    expect(seen).toContain('"code":"STAGE_CONFLICT","message":"막힘"');
    expect(seen).toContain('새로 읽기');
    expect(seen).not.toContain('알림');
  });

  it.each(both)('다시 보내도 안 되면 나중 까닭을 알린다 %#', async (html, route) => {
    const retry: Retry = async () => ({ ok: false, data: { message: '두 번째도 막힘' } });
    expect(await sameAsOld({ html, replies: { [route]: refused }, retry })).toContain('두 번째도 막힘');
  });

  it.each(both)('다시 보내지 않으면 처음 까닭을 알린다 %#', async (html, route) => {
    expect(await sameAsOld({ html, replies: { [route]: refused }, retry: async () => null })).toContain('["알림","막힘');
  });
});

describe('두 번 보내지 않기', () => {
  it('화면을 떠나면 더 듣지 않는다', async () => {
    const leaving = new AbortController();
    const seen = await press(() => { startOrderButtons(leaving.signal); leaving.abort(); }, { html: COMPLETE });
    expect(seen).toMatchObject({ happened: [], sent: [] });
  });

  it('옛 스크립트가 이미 듣고 있으면 새로 듣지 않는다', async () => {
    FLAGS.forEach((flag) => vi.stubGlobal(flag, true));
    expect(await press(startOrderButtons, { html: COMPLETE })).toMatchObject({ happened: [], sent: [] });
    expect(await press(startOrderButtons, { html: DRAWING })).toMatchObject({ happened: [], sent: [] });
  });
});
