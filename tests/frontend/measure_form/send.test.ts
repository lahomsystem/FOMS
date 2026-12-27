/** 채널톡 · 알림톡 · 공유 주소를 보낼 때 요청과 안내 글이 옛 양식과 같은지 견준다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import type { OpenOrder } from '../../../frontend/measure_form/model';
import * as send from '../../../frontend/measure_form/send';
import * as share from '../../../frontend/measure_form/share-link';
import { setState } from '../../../frontend/measure_form/state';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { call, FULL_ORDER, loadOldForm, openOrder, watch } from './support/old-form-c';
import type { Case, Form } from './support/old-form-c';

const old = loadOldForm(['requestPush', 'requestChannelPush', 'requestAlimtalk', 'requestShare', 'publishAlimtalkTrace']);
const oldReason = Reflect.get(window, 'erpAlimtalkReasonLabel') as (code: unknown) => string;
const now = { ...send, ...share, open: (order: OpenOrder | null) => setState(order as OpenOrder) } as unknown as Form;

const PUSH = 'POST /api/channel/push-manual';
const PREVIEW = 'GET /api/kakao/alimtalk/preview/7';
const TALK = 'POST /api/kakao/alimtalk/send-manual/7';
const CREATE = 'POST /api/share/create/7';
const SMS = 'POST /api/share/send-sms/5';
const READ = 'GET /api/orders/7/structured';
const SAVE = 'PUT /api/orders/7/structured';

const order = openOrder(FULL_ORDER);
const press = (name: string, ...args: unknown[]) => (form: Form): void => { call(form, name, ...args); };
const latest: Reply = () => json({ success: true, mutation_version: 4 });
const refused = (error?: unknown): Reply => () => json({ success: false, error }, 400);

afterEach(() => { vi.unstubAllGlobals(); });

async function sameAsOld(given: Case): Promise<string> {
  const before = await watch(old, given);
  const after = await watch(now, given);
  expect(after).toEqual(before);
  return JSON.stringify(after);
}

/** 답이 이상하게 오는 여러 경우. 어느 것이든 직원에게 실패를 알려야 한다. */
const BROKEN: Reply[] = [() => cut, () => page(502), () => json(null), () => json({}), () => json({ success: true }),
  () => json({ success: true, data: {} }), refused(), refused('auth'), refused('처음 보는 코드'), () => json({ success: false, message: '안 됩니다' }, 400),
  () => json({ success: false, data: { error: 'balance' } })];

async function brokenAnswers(route: string, act: Case['act'], replies: Record<string, Reply> = {}): Promise<void> {
  for (const reply of BROKEN) await sameAsOld({ order, act, replies: { [READ]: latest, ...replies, [route]: reply } });
}

/** 답을 기다리는 사이 다른 주문을 열거나 양식을 닫는다. */
async function leftMeanwhile(route: string, act: Case['act'], replies: Record<string, Reply> = {}): Promise<void> {
  for (const next of [openOrder({}, {}, { orderId: '8' }), null]) {
    for (const answer of [json({ success: true, data: { sent: true, last: { sent_at: 'x' } } }), cut]) {
      const waiting = new Map<Form, ReturnType<typeof delayed>>();
      let current: Form = old;
      await sameAsOld({
        order,
        replies: { ...replies, [route]: () => { const late = delayed(); waiting.set(current, late); return late.reply; } },
        act: async (form) => {
          current = form;
          await act(form);
          await vi.waitFor(() => { expect(waiting.has(form)).toBe(true); });
          form.open(next && structuredClone(next));
          waiting.get(form)?.send(answer);
        },
      });
    }
  }
}

describe('채널톡', () => {
  const RESEND = refused('재전송 시 변경 내용을 입력해 주세요');

  it('실측 글과 발주 글을 옛 요청 그대로 보내고 번호를 맞춘다', async () => {
    const replies = { [PUSH]: latest, [READ]: latest };
    expect(await sameAsOld({ order, act: press('requestChannelPush'), replies })).toContain('영발 PUSH 전송 완료');
    const seen = await sameAsOld({ order, act: press('requestPush', 'drawing'), replies });
    expect(seen).toContain('발주 PUSH 전송 완료');
    expect(seen).toContain('"mutationVersion":4');
  });

  it('이미 보낸 주문이면 바뀐 내용을 한 번 묻고 다시 보낸다', async () => {
    let asked = 0;
    const second: Reply = () => { asked += 1; return asked % 2 ? json({ success: false, error: '재전송 시 변경 내용 필수' }, 400) : json({ success: true }); };
    const seen = await sameAsOld({ order, act: press('requestPush', 'drawing'), replies: { [PUSH]: second, [READ]: latest }, prompt: ' 색상 바뀜 ' });
    expect(seen).toContain('\\"change_note\\":\\"색상 바뀜\\"');
    await sameAsOld({ order, act: press('requestPush', 'measurement'), replies: { [PUSH]: RESEND }, prompt: '바뀜' });
    for (const prompt of [null, '', '  ']) {
      expect(await sameAsOld({ order, act: press('requestPush', 'measurement'), replies: { [PUSH]: RESEND }, prompt })).toContain('채널톡 전송 취소');
    }
  });

  it('채널톡 답이 잘못되거나 그사이 주문이 바뀌어도 옛것과 같다', async () => {
    await brokenAnswers(PUSH, press('requestPush', 'drawing'));
    await leftMeanwhile(PUSH, press('requestPush', 'drawing'));
  });

  it('열린 주문이 없거나 고칠 수 없는 주문이면 보내지 않는다', async () => {
    for (const closed of [null, openOrder({})]) expect(await sameAsOld({ order: closed, act: press('requestChannelPush') })).not.toContain('요청');
  });
});

describe('알림톡', () => {
  const ready = { configured: true, eligible: true, text: '홍길동 님\n실측 안내' };
  const shown = (data: object): Record<string, Reply> => ({ [PREVIEW]: () => json({ success: true, data }) });
  const sent: Reply = () => json({ success: true, data: { sent: true, last: { sent_at: '2026-03-05', status: 'sent' } } });
  const act = press('requestAlimtalk');

  it('보낼 글을 보여 주고 물은 뒤 보내고 기록을 알린다', async () => {
    const seen = await sameAsOld({ order, act, replies: { ...shown(ready), [TALK]: sent } });
    expect(seen).toContain('알림톡 발송 완료');
    expect(seen).toContain('"알림",{"record"');
    for (const last of [{ sent_at: 'x' }, { error: 'auth' }, {}, null]) {
      await sameAsOld({ order, act, replies: { ...shown({ ...ready, text: null, last }), [TALK]: sent }, agree: () => false });
    }
  });

  it('보낼 수 없으면 까닭을 알린다', async () => {
    for (const data of [{}, { configured: true }, { configured: true, ineligible_reason: 'partner_order' }]) {
      expect(await sameAsOld({ order, act, replies: shown(data) })).not.toContain('물음');
    }
    expect(await sameAsOld({ order: null, act })).not.toContain('요청');
  });

  it('알림톡 답이 잘못되거나 그사이 주문이 바뀌어도 옛것과 같다', async () => {
    await brokenAnswers(PREVIEW, act);
    await brokenAnswers(TALK, act, shown(ready));
    const failed: Reply = () => json({ success: false, data: { sent: false, error: 'balance', last: { error: 'balance' } } });
    await sameAsOld({ order, act, replies: { ...shown(ready), [TALK]: failed } });
    await leftMeanwhile(PREVIEW, act);
    await leftMeanwhile(TALK, act, shown(ready));
  });

  it('기록을 비워서도 알린다', async () => {
    for (const record of [null, undefined, { sent_at: 'x' }]) await sameAsOld({ order, act: press('publishAlimtalkTrace', record) });
  });

  it('주문이 스크립트보다 먼저 왔으면 스크립트가 모두 돈 뒤에 보낸 기록을 한 번 더 알린다', () => {
    const heard: unknown[] = [];
    const listen = (event: Event): void => { heard.push((event as CustomEvent<{ record: unknown }>).detail.record); };
    const record = { sent_at: '2026-01-02 10:00' };
    const ready = vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive');
    document.addEventListener('foms:alimtalk-trace-update', listen);
    setState(openOrder({ ...FULL_ORDER, alimtalk_measurement: record }));
    send.publishAgainWhenReady();
    document.dispatchEvent(new Event('DOMContentLoaded'));
    document.dispatchEvent(new Event('DOMContentLoaded'));
    expect(heard).toEqual([record]);
    ready.mockReturnValue('complete');
    send.publishAgainWhenReady();
    document.dispatchEvent(new Event('DOMContentLoaded'));
    document.removeEventListener('foms:alimtalk-trace-update', listen);
    ready.mockRestore();
    expect(heard).toHaveLength(1);
  });

  it('까닭 글을 옛 이름으로 내놓되, 먼저 건 것이 있으면 그대로 둔다', () => {
    const NAME = 'erpAlimtalkReasonLabel';
    const first = (): string => '먼저 건 것';
    Reflect.set(window, NAME, first);
    send.offerAlimtalkReason();
    expect(Reflect.get(window, NAME)).toBe(first);
    Reflect.deleteProperty(window, NAME);
    send.offerAlimtalkReason();
    const reason = Reflect.get(window, NAME) as (code: unknown) => string;
    const codes = ['order_not_found', 'partner_order', 'not_configured', 'not_eligible', 'no_valid_phone', 'brand_profile_missing', 'auth',
      'balance', 'template_mismatch', 'invalid_phone', 'length_exceeded', 'network', '모르는 코드', '', null, undefined, 0, 7];
    for (const code of codes) expect(reason(code)).toBe(oldReason(code));
  });
});

describe('공유 주소', () => {
  const act = press('requestShare');
  const made: Reply = () => json({ success: true, data: { url: 'https://foms.test/s/abc', share_id: 5, token: 'abc' } });
  const sent: Reply = () => json({ success: true, data: { sent: true } });
  const copy = (): Promise<void> => Promise.resolve();

  it('주소를 만들어 복사하고 문자로 보낸다', async () => {
    const seen = await sameAsOld({ order, act, copy, replies: { [CREATE]: made, [SMS]: sent } });
    expect(seen).toContain('공유 링크 복사됨');
    expect(seen).toContain('문자 발송 완료');
    await sameAsOld({ order, act, copy: () => Promise.reject(new Error('막힘')), replies: { [CREATE]: made, [SMS]: sent } });
    await sameAsOld({ order, act, replies: { [CREATE]: made, [SMS]: sent } });
  });

  it('묻는 말에 아니라고 하면 거기서 멈춘다', async () => {
    expect(await sameAsOld({ order, act, agree: () => false })).not.toContain('요청');
    const noSms = (text: string): boolean => !text.includes('문자');
    expect(await sameAsOld({ order, act, copy, agree: noSms, replies: { [CREATE]: made } })).not.toContain('send-sms');
    expect(await sameAsOld({ order: null, act })).not.toContain('물음');
  });

  it('공유 답이 잘못되거나 그사이 주문이 바뀌어도 옛것과 같다', async () => {
    await brokenAnswers(CREATE, act);
    await brokenAnswers(SMS, act, { [CREATE]: made });
    for (const code of ['order_not_found', 'partner_order', 'token_mismatch', 'share_expired', 'share_revoked', 'no_valid_phone', 'not_configured', 'duplicate_send']) {
      await sameAsOld({ order, act, replies: { [CREATE]: refused(code) } });
    }
    await leftMeanwhile(CREATE, act);
    await leftMeanwhile(SMS, act, { [CREATE]: made });
  });
});

describe('저장하지 않은 것이 있을 때', () => {
  const changed = (more: Partial<OpenOrder> = {}): OpenOrder => openOrder(FULL_ORDER, {}, { dirty: true, ...more });
  const acts = [press('requestAlimtalk'), press('requestShare'), press('requestPush', 'drawing')];
  const after: Record<string, Reply> = { [READ]: latest, [PREVIEW]: refused('not_eligible'), [CREATE]: refused(), [PUSH]: latest };

  it('먼저 저장하고 나서 보낸다', async () => {
    for (const act of acts) {
      const seen = await sameAsOld({ order: changed(), act, replies: { ...after, [SAVE]: latest } });
      expect(seen.indexOf('"PUT"')).toBeGreaterThan(-1);
      expect(seen).toMatch(/"PUT".*(preview|share\/create|push-manual)/);
    }
  });

  it('저장하지 못했으면 보내지 않고 알린다', async () => {
    const failures: Reply[] = [() => cut, () => json({ success: false, message: '안 됩니다' }, 400), () => json({ success: false }, 409)];
    for (const act of acts) {
      for (const failure of failures) {
        expect(await sameAsOld({ order: changed(), act, replies: { ...after, [SAVE]: failure } })).not.toMatch(/preview|share\/create|push-manual/);
      }
      expect(await sameAsOld({ order: changed({ saving: true }), act })).toContain('저장 중입니다');
      expect(await sameAsOld({ order: changed({ conflict: true }), act })).toContain('충돌');
    }
  });
});
