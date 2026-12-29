import { beforeEach, describe, expect, it, vi } from 'vitest';
import { guardFetch } from '../../../frontend/order_hold/gate/fetch';
import { quietAlerts } from '../../../frontend/order_hold/gate/quiet';
import type { Question } from '../../../frontend/order_hold/lib/types';
import { settled, textOf } from '../support/screen';
import { anOrder, aQuestion, asked, dialog, HOLD, key, openPage, press } from './scene';

interface Call { url: string; init: RequestInit }
type Reply = [status: number, body: unknown];

let calls: Call[];
let replies: Reply[];

beforeEach(() => {
  openPage();
  calls = [];
  replies = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const [status, body] = replies.shift() ?? [500, null];
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
  }));
  guardFetch();
});

const post = (url: string, body: BodyInit | null, headers: Record<string, string> = { 'Content-Type': 'application/json' }): Promise<Response> => (
  fetch(url, { method: 'POST', headers, body }));
const sentBody = (at: number): unknown => JSON.parse(String(calls[at]?.init.body));
const ask = (more: Partial<Question> = {}): Reply => [409, asked(aQuestion(more))];
const DONE: Reply = [200, { success: true }];

/** 물음이 뜰 때까지 기다린 뒤 누르고, 부른 쪽이 받은 답을 돌려준다. */
async function answer(reply: Promise<Response>, name: string | null): Promise<{ status: number; body: Record<string, unknown> }> {
  await settled();
  expect(dialog()).not.toBeNull();
  if (name) await press(name);
  else key('Escape');
  const response = await reply;
  return { status: response.status, body: await response.json() as Record<string, unknown> };
}

describe('주문 하나를 넘길 때', () => {
  it('고른 값을 붙여 다시 보내고 그 답을 부른 쪽에 준다', async () => {
    replies = [ask(), DONE];
    const leaving = new AbortController();
    const reply = fetch('/api/orders/7/quest/approve', {
      method: 'POST', signal: leaving.signal, headers: { 'Content-Type': 'application/json', 'Idempotency-Key': 'k1', 'If-Match': '3' },
      body: JSON.stringify({ team: 'CS', idempotency_key: 'k1' }),
    });
    const { status } = await answer(reply, 'keep');
    expect(status).toBe(200);
    const again = calls[1]?.init;
    const headers = new Headers(again?.headers);
    expect(again?.signal).toBeUndefined();
    expect(headers.get('If-Match')).toBe('3');
    expect(headers.get('Idempotency-Key')).not.toBe('k1');
    expect(sentBody(1)).toEqual({ team: 'CS', hold_choice: 'keep', idempotency_key: headers.get('Idempotency-Key') });
    expect(textOf(document.body, '.hd-toast')).toBe('보류한 채 ‘시공’ 단계로 넘겼습니다.');
  });

  it('폼으로 보낸 것과 본문이 없던 것에도 붙인다', async () => {
    const form = new FormData();
    form.append('photo', new File(['x'], 'a.jpg'));
    form.append('team', 'CS');
    replies = [ask(), DONE, ask(), DONE, ask(), DONE];
    await answer(post('/api/a', form, {}), 'release');
    const sent = calls[1]?.init.body as FormData;
    expect([sent.get('hold_choice'), sent.get('team'), (sent.get('photo') as File).name]).toEqual(['release', 'CS', 'a.jpg']);
    expect(new Headers(calls[1]?.init.headers).has('Content-Type')).toBe(false);
    expect(form.has('hold_choice')).toBe(false);
    await answer(post('/api/b', new URLSearchParams({ team: 'CS' }), {}), 'keep');
    expect(String(calls[3]?.init.body)).toBe('team=CS&hold_choice=keep');
    await answer(fetch('/api/c', { method: 'POST' }), 'keep');
    expect(sentBody(5)).toEqual({ hold_choice: 'keep' });
    expect(new Headers(calls[5]?.init.headers).get('Content-Type')).toBe('application/json');
  });

  it('닫으면 처음 답의 글만 바꿔 주고, 그 글의 경고창은 띄우지 않는다', async () => {
    const shown = vi.fn();
    vi.stubGlobal('alert', shown);
    quietAlerts();
    replies = [ask()];
    const { status, body } = await answer(post('/api/a', '{}'), null);
    expect([status, body.code, body.message, body.left_as_is]).toEqual([409, 'HOLD_CONFIRM', '넘기지 않고 그대로 두었습니다.', true]);
    expect(calls).toHaveLength(1);
    window.alert(`처리하지 못했습니다: ${String(body.message)} (HOLD_CONFIRM)`);
    expect(shown).not.toHaveBeenCalled();
    expect(textOf(document.body, '.hd-toast')).toBe('넘기지 않고 그대로 두었습니다.');
    window.alert(`저장은 됐지만 도면 단계로 넘기지 못했습니다.\n${String(body.message)}`);
    window.alert('저장했습니다. 단계는 넘기지 않고 그대로 두었습니다.');
    expect(textOf(document.body, '.hd-toast')).toBe('저장했습니다. 단계는 넘기지 않고 그대로 두었습니다.');
    window.alert('다른 글');
    expect(shown.mock.calls).toEqual([['저장은 됐지만 도면 단계로 넘기지 못했습니다.'], ['다른 글']]);
  });

  it('표의 칸을 바꾸다 닫으면 화면을 새로 읽어 저장하지 않은 값을 지운다', async () => {
    const reload = vi.fn();
    vi.stubGlobal('location', { href: window.location.href, origin: window.location.origin, reload });
    replies = [ask(), ask()];
    await answer(post('/api/orders/7/quest/approve', '{}'), null);
    expect(reload).not.toHaveBeenCalled();
    await answer(post('/api/update_order_field', '{"order_id":7,"field":"status","value":"CS"}'), null);
    expect(reload).toHaveBeenCalledOnce();
    expect(sessionStorage.getItem('foms:hold-toast')).toBe('넘기지 않고 그대로 두었습니다.');
  });

  it('고른 뒤 다른 까닭으로 막혀 값을 더해 다시 보내면 또 묻지 않지만, 똑같이 다시 누르면 묻는다', async () => {
    replies = [ask(), [409, { success: false, code: 'OVERRIDE_REQUIRED', message: '사유가 필요합니다.' }], ask(), DONE, ask()];
    await answer(post('/api/a', '{"team":"CS"}'), 'keep');
    const retried = await post('/api/a', '{"team":"CS","admin_override":true}');
    expect(retried.status).toBe(200);
    expect(sentBody(3)).toEqual({ team: 'CS', admin_override: true, hold_choice: 'keep' });
    await answer(post('/api/a', '{"team":"CS"}'), null);
  });

  it.each([
    [{}, ['보류한 채 넘기기', '보류 풀고 넘기기'], '그래도 ‘시공’ 단계로 넘길까요? 보류한 채 넘기면 다음 단계에서도 보류로 보입니다.'],
    [{ can_release: false }, ['보류한 채 넘기기'], '그래도 ‘시공’ 단계로 넘길까요? 보류한 채 넘기면 다음 단계에서도 보류로 보입니다.'],
    [{ stage: 'CS', next_stage: 'COMPLETED', next_stage_name: '완료', completes: true }, ['보류 풀고 완료하기'], '완료하면 보류도 함께 끝납니다.'],
    [{ next_stage: 'PRODUCTION', next_stage_name: '생산' }, ['보류한 채 진행하기', '보류 풀고 진행하기'], '그래도 진행할까요? 보류한 채 진행하면 계속 보류로 보입니다.'],
  ])('일에 맞는 물음과 단추가 나온다 (%#)', async (more, buttons, text) => {
    replies = [ask(more)];
    const reply = post('/api/a', '{}');
    await settled();
    expect([...document.querySelectorAll('.hd-dlg__f button')].map((button) => button.textContent)).toEqual(buttons);
    expect(textOf(document.body, '.hd-note')).toBe(text);
    await answer(reply, null);
  });

  it('일부만 멈춘 주문이면 멈춘 제품을 보여 준다', async () => {
    replies = [ask({ hold: { ...HOLD, scope: 'some', items: ['신발장'] } })];
    const reply = post('/api/a', '{}');
    await settled();
    expect([textOf(document.body, 'h2'), textOf(document.body, '.hd-only')]).toEqual(['보류 중인 제품이 있습니다', '신발장만 멈춤']);
    await answer(reply, null);
  });

  it('물음 둘이 겹치면 차례로 묻는다', async () => {
    replies = [ask(), ask({ order_id: 8, customer_name: '김철수' }), DONE, DONE];
    const first = post('/api/a', '{}');
    const second = post('/api/b', '{}');
    await settled();
    expect(textOf(document.body, '.hd-dlg__h')).toContain('홍길동 #7');
    await answer(first, 'keep');
    await settled();
    expect(textOf(document.body, '.hd-dlg__h')).toContain('김철수 #8');
    await answer(second, 'keep');
  });
});

it('보류와 상관없는 답은 받은 그대로 돌려준다', async () => {
  const kept = new Response('{"success":false,"code":"STEPS_INCOMPLETE"}', { status: 409, headers: { 'Content-Type': 'application/json' } });
  vi.stubGlobal('fetch', vi.fn(async () => kept));
  guardFetch();
  const reply = await post('/api/a', '{}');
  expect(reply).toBe(kept);
  expect(reply.bodyUsed).toBe(false);
  expect(dialog()).toBeNull();
});

describe('여러 건을 넘길 때', () => {
  const held = { ...aQuestion(), order_id: 7 };
  const URL = '/api/bulk_update_order_status';
  const BODY = JSON.stringify({ order_ids: ['7', '8'], status: 'CONSTRUCTION' });
  const left = { success: true, updated: 1, blocked_steps_incomplete: [9], blocked_hold: [held], message: '1건은 검수 전입니다. 1건은 보류 중이라 바꾸지 않았습니다.' };

  it('보류한 주문만 다시 보내고 두 답을 합친다', async () => {
    replies = [[200, left], [200, { success: true, updated: 1, blocked_steps_incomplete: [] }]];
    const { body } = await answer(post(URL, BODY), 'release');
    expect(sentBody(1)).toEqual({ order_ids: [7], status: 'CONSTRUCTION', hold_choice: 'release' });
    expect(body).toEqual({ success: true, updated: 2, blocked_steps_incomplete: [9], message: '1건은 검수 전입니다.' });
  });

  it('무엇을 바꿨고 무엇이 멈춰 있는지 보여 주고, 닫으면 처음 답을 그대로 준다', async () => {
    replies = [[200, left]];
    const reply = post(URL, BODY);
    await settled();
    expect(textOf(document.body, '.hd-dlg__h')).toBe('보류 중인 주문이 1건 있습니다보류하지 않은 1건은 바꿨습니다.');
    expect(textOf(document.body, '.hd-many')).toBe('홍길동 #7자재가 안 들어옴');
    expect((await answer(reply, null)).body).toEqual(left);
  });

  it('모두 보류한 주문이면 두 번째 답을 준다', async () => {
    const url = '/api/orders/workflow/stage-override/bulk';
    replies = [[409, { success: false, code: 'HOLD_CONFIRM', message: '모두 보류 중입니다.', data: { blocked_hold: [held] } }], [200, { success: true, data: { updated: 1 } }], [409, { success: false, code: 'HOLD_CONFIRM', message: '모두 보류 중입니다.', data: { blocked_hold: [held] } }]];
    const body = JSON.stringify({ order_ids: [7], to_stage: 'CONSTRUCTION' });
    expect((await answer(post(url, body), 'keep')).body).toEqual({ success: true, data: { updated: 1 } });
    expect((await answer(post(url, body), null)).body).toMatchObject({ code: 'HOLD_CONFIRM', message: '넘기지 않고 그대로 두었습니다.' });
  });

  it('보류한 주문을 못 넘겼으면 까닭을 알리고, 먼저 바꾼 답은 그대로 준다', async () => {
    replies = [[200, left], [409, { success: false, message: '검수가 끝나지 않았습니다.' }]];
    expect((await answer(post(URL, BODY), 'keep')).body).toEqual(left);
    expect(textOf(document.body, '.hd-toast')).toBe('검수가 끝나지 않았습니다.');
  });
});

describe("상태에서 '보류'를 골랐을 때", () => {
  const NEEDED: Reply = [409, { success: false, code: 'HOLD_REASON_NEEDED', message: '까닭을 먼저 골라 주세요.', data: null }];

  it('그 주문의 보류 창을 띄우고, 닫으면 조용히 끝난다', async () => {
    replies = [NEEDED, [200, { success: true, data: anOrder() }]];
    const { body } = await answer(post('/api/update_order_status', '{"order_id":7,"status":"ON_HOLD"}'), null);
    expect(calls[1]?.url).toBe('/api/orders/7/hold');
    expect(body.message).toBe('보류하지 않았습니다.');
  });

  it('여러 건이면 서버의 글을 그대로 보인다', async () => {
    replies = [NEEDED];
    const reply = await post('/api/bulk_update_order_status', '{"order_ids":[7,8],"status":"ON_HOLD"}');
    expect(((await reply.json()) as { message: string }).message).toBe('까닭을 먼저 골라 주세요.');
  });
});
