/** 주문 불러오기와 실측 끝내기가 옛 실측 양식과 똑같이 움직이는지 본다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { requestComplete } from '../../../frontend/measure_form/complete';
import { load } from '../../../frontend/measure_form/load';
import type { OpenOrder } from '../../../frontend/measure_form/model';
import { setState, state } from '../../../frontend/measure_form/state';
import { cut, delayed, json, page, startServer, type Reply, type Server } from '../support/server';
import { oldForm } from './support/old-form-a';
import { CS_TEAM, FACTORY2 } from './support/old-form-b';

const SCREEN = `
  <div class="foms-tablet-measure-card is-active"></div>
  <div class="foms-tablet-measure-detail" data-orderer-options='["가나가구"]'>
    <b data-foms-tmf-ordernum></b>
    <span data-foms-tmf-autosave><i data-foms-tmf-autosave-text>자동저장됨</i></span>
    <button type="button" data-foms-tmf-tab="order"></button><button type="button" data-foms-tmf-tab="calc"></button>
    <button type="button" data-foms-tablet-measure-complete></button>
    <p data-foms-tablet-measure-status>앞 주문의 글</p>
    <div data-foms-tablet-measure-detail data-factory2-label="${FACTORY2}" data-cs-team-short="${CS_TEAM}"></div>
  </div>`;

const ORDER = {
  success: true,
  received_date: '2026-01-02',
  is_regional: 1,
  construction_type: '하우드',
  notes: '메모',
  structured_schema_version: 3,
  structured_confidence: 0,
  mutation_version: 12,
  can_toggle_factory2_flag: false,
  structured_data: {
    workflow: { stage: 'MEASURE' },
    parties: { customer: { name: '홍길동', phone: '010-0000-0000' }, orderer: { name: ' 다라가구 ' } },
    items: [{ name: '붙박이장', price: '1,000,000', spec_rows: [{ w: '1200+600', d: 600, h: 2300 }] }],
    payment: { deposit: '300,000', free_input: '배송비: 50,000', deposit_confirmed: 1, balance_method: '카드' },
    payments: { cash_receipt: { value: '010-0000-0000' } },
  },
};

interface Side {
  load(orderId: string, ctx?: unknown): Promise<unknown>;
  complete(): void;
  state(): Record<string, unknown> | null;
  setState(next: unknown): void;
}

const sides: Record<'옛것' | '새것', () => Side> = {
  옛것: () => {
    const old = oldForm(['load', 'requestComplete']);
    return {
      load: (id, ctx) => old.load?.(id, ctx) as Promise<unknown>,
      complete: () => { old.requestComplete?.(); },
      state: old.getState,
      setState: old.setState,
    };
  },
  새것: () => ({
    load: (id, ctx) => load(id, ctx as never),
    complete: requestComplete,
    state: () => state as unknown as Record<string, unknown>,
    setState: (next) => { setState(next as OpenOrder); },
  }),
};

const settle = async (): Promise<void> => { await vi.advanceTimersByTimeAsync(50); };

/** 같은 일을 옛것과 새것에 시키고, 화면 · 주문 · 보낸 요청 · 물은 말을 모아 견준다. */
async function sameWork(replies: Record<string, Reply>, work: (side: Side, server: Server) => Promise<void>): Promise<string> {
  const seen: unknown[] = [];
  for (const make of [sides.옛것, sides.새것]) {
    document.body.innerHTML = SCREEN;
    const asked = vi.mocked(window.confirm);
    asked.mockClear();
    const server = startServer();
    for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
    const side = make();
    side.setState(null);
    await work(side, server);
    await settle();
    seen.push({ screen: document.body.innerHTML, state: JSON.stringify(side.state()), sent: server.requests, asked: asked.mock.calls });
  }
  expect(seen[1]).toStrictEqual(seen[0]);
  return JSON.stringify(seen[1]);
}

const READ = 'GET /api/orders/7/structured';
const PHOTOS = 'GET /api/orders/7/attachments';
const APPROVE = 'POST /api/orders/7/quest/approve';
const opened = { [READ]: () => json(ORDER), [PHOTOS]: () => json({ success: true, attachments: [] }) };

const text = (selector: string): string => document.querySelector(selector)?.textContent ?? '';
const STATUS = '[data-foms-tablet-measure-status]';
const FORM = 'div[data-foms-tablet-measure-detail]';
const completeButton = (): HTMLButtonElement => document.querySelector('[data-foms-tablet-measure-complete]') as HTMLButtonElement;

beforeEach(() => {
  vi.useFakeTimers();
  window.confirm = vi.fn(() => true);
});

afterEach(() => {
  setState(null as unknown as OpenOrder);
  vi.useRealTimers();
});

describe('주문 불러오기', () => {
  it('연 주문의 모든 칸과 화면이 옛것과 같다', async () => {
    await sameWork(opened, async (side) => { await side.load('7', { customer: '홍길동' }); });
    expect(state.amounts).toMatchObject({ deposit: 300000, freeText: '배송비', freeAmount: 50000, cashReceipt: '010-0000-0000' });
    expect(state).toMatchObject({ ordererDirect: true, mutationVersion: 12, canToggleFlags: true, canToggleFactory2: false });
    expect(text('[data-foms-tmf-ordernum]')).toBe('#7');
    expect(completeButton().hidden).toBe(false);
  });

  it.each([
    ['비어 있는 주문', { success: true }],
    ['문서가 null 인 주문', { success: true, structured_data: null, structured_confidence: null, mutation_version: '12' }],
    ['결제 묶음이 글자인 주문', { success: true, structured_data: { payment: '글자', items: [] } }],
    ['보기에 있는 발주사의 도면 단계 주문', {
      ...ORDER, can_toggle_order_flags: false, structured_data: { workflow: { stage: 'DRAWING' }, parties: { orderer: { name: '가나가구' } }, items: [{}] },
    }],
  ])('%s도 옛것과 같게 연다', async (_name, reply) => {
    await sameWork({ ...opened, [READ]: () => json(reply) }, async (side) => { await side.load('7'); });
    expect(state.orderId).toBe('7');
  });

  it('답을 기다리는 동안 앞 주문의 글 · 저장 표시 · 완료 단추를 치운다', async () => {
    const late = delayed();
    await sameWork({ ...opened, [READ]: () => late.reply }, async (side) => {
      void side.load('7');
      await settle();
      expect(text(FORM)).toBe('주문 원장 불러오는 중…');
      expect(text(STATUS)).toBe('');
      expect(completeButton().hidden).toBe(true);
    });
    late.send(json(ORDER));
    await settle();
  });

  it.each<[string, Reply]>([
    ['서버가 안 된다고 하면', () => json({ success: false }, 404)],
    ['빈 답이 오면', () => json(null)],
    ['JSON 이 아닌 화면이 오면', () => page(500)],
    ['인터넷이 끊기면', () => cut],
  ])('%s 불러오지 못했다고 알린다', async (_name, reply) => {
    await sameWork({ [READ]: reply }, async (side) => { await side.load('7'); });
    expect(text(FORM)).toBe('주문 원장을 불러오지 못했습니다.');
  });

  it('저장하지 못한 입력이 있으면 묻고, 아니라고 하면 옮기지 않는다', async () => {
    vi.mocked(window.confirm).mockReturnValue(false);
    const seen = await sameWork(opened, async (side) => {
      side.setState({ orderId: '3', conflict: true, dirty: true, structured: {} });
      await side.load('7');
    });
    expect(state.orderId).toBe('3');
    expect(seen).toContain('저장하지 못한 입력이 있습니다. 다른 주문으로 옮기면 입력한 내용이 사라집니다. 옮길까요?');
    expect(seen).toContain('"sent":[]');
  });

  it('저장하지 못한 입력이 있어도 옮기겠다고 하거나 같은 주문이면 새로 연다', async () => {
    for (const [orderId, times] of [['3', 1], ['7', 0]] as const) {
      await sameWork(opened, async (side) => {
        side.setState({ orderId, conflict: true, dirty: true, structured: {} });
        await side.load('7');
        expect(window.confirm).toHaveBeenCalledTimes(times);
      });
      expect(state.dirty).toBe(false);
    }
  });

  it('앞 주문에 아직 저장하지 않은 것이 있으면 그것부터 저장한다', async () => {
    const third = { 'PUT /api/orders/3/structured': () => json({ success: true, mutation_version: 5 }) };
    await sameWork({ ...opened, ...third, 'GET /api/orders/3/structured': () => json(ORDER) }, async (side, server) => {
      server.on('GET /api/orders/3/attachments', () => json({ success: true, attachments: [] }));
      await side.load('3');
      (side.state() as unknown as OpenOrder).dirty = true;
      await side.load('7');
      await settle();
      expect(server.sentTo('PUT /api/orders/3/structured')).toHaveLength(1);
    });
    expect(state.orderId).toBe('7');
  });
});

describe('실측 끝내기', () => {
  const saved = { ...opened, 'PUT /api/orders/7/structured': () => json({ success: true, mutation_version: 13 }) };

  async function finish(replies: Record<string, Reply>): Promise<string> {
    return sameWork(replies, async (side) => {
      await side.load('7');
      await settle();
      side.complete();
      side.complete(); // 두 번 눌러도 한 번만 보낸다.
      await settle();
    });
  }

  it('저장한 다음 단계를 넘기고, 주문을 다시 불러온다', async () => {
    const seen = await finish({ ...saved, [APPROVE]: () => json({ success: true }) });
    expect(seen.split('/quest/approve')).toHaveLength(2);
    expect(text(STATUS)).toBe('도면 단계로 넘겼습니다');
    expect(document.querySelector('.is-completed')).not.toBeNull();
    expect(completeButton().disabled).toBe(false);
  });

  it.each<[string, Reply, string]>([
    ['서버가 거절하면', () => json({ success: false, message: '권한이 없습니다' }, 403), '권한이 없습니다'],
    ['까닭이 error 에 있으면', () => json({ success: false, error: '단계가 다릅니다' }), '단계가 다릅니다'],
    ['까닭이 없으면', () => json(null, 500), '넘기지 못했습니다'],
    ['인터넷이 끊기면', () => cut, '네트워크 오류 — 넘기지 못했습니다(입력 내용은 저장됨)'],
  ])('%s 넘기지 못했다고 알리고 단추를 다시 푼다', async (_name, reply, told) => {
    await finish({ ...saved, [APPROVE]: reply });
    expect(text(STATUS)).toBe(told);
    expect(completeButton().disabled).toBe(false);
    expect(document.querySelector('.is-completed')).toBeNull();
  });

  it('저장하지 못하면 단계를 넘기지 않는다', async () => {
    const seen = await finish({ ...opened, 'PUT /api/orders/7/structured': () => json({ success: false, message: '저장 안 됨' }, 400) });
    expect(seen).not.toContain('/quest/approve');
    expect(completeButton().disabled).toBe(false);
  });

  it('아니라고 하거나, 고칠 수 없거나, 실측 단계가 아니면 아무것도 보내지 않는다', async () => {
    vi.mocked(window.confirm).mockReturnValue(false);
    expect(await finish(opened)).not.toContain('PUT');
    await finish({ ...opened, [READ]: () => json({ success: true, structured_data: {} }) });
    expect(text(STATUS)).toBe('이 주문은 실측 폼으로 완료할 수 없습니다.');
    await finish({ ...opened, [READ]: () => json({ success: true, structured_data: { items: [{}], workflow: { stage: 'DRAWING' } } }) });
    expect(text(STATUS)).toBe('실측 단계 주문만 도면으로 전달할 수 있습니다.');
  });
});
