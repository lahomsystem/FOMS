import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import type { OrderHold } from '../../../frontend/order_hold/lib/types';
import { need, settled, textOf } from '../support/screen';
import { json, startServer, type Server } from '../support/server';
import { anOrder, dialog, HOLD, openPage, pick, pickReason, press } from './scene';

const URL = '/api/orders/7/hold';
const PAGE = `<div class="card-header hd-head" data-hold-order="7"><div>ERP Order <span data-hold-mark hidden></span></div>
  <div data-hold-now role="status" hidden></div><span data-hold-button hidden></span></div>
  <input id="erp-construction-date" value="2027-01-15"><textarea id="memo">적던 글</textarea>
  <div id="erp-items"><div class="erp-item-row" data-item-uid="a"><input data-erp="construction_date" value="2027-01-15"></div>
  <div class="erp-item-row" data-item-uid="b"><input data-erp="construction_date" value="2027-01-30"></div></div>
  <select id="erp-workflow-stage"><option value="CONFIRM">고객컨펌</option><option value="PRODUCTION">생산</option><option value="CONSTRUCTION">시공</option><option value="CS">CS</option><option value="COMPLETED">완료</option></select>`;
const page = window as unknown as Record<string, unknown>;

let server: Server;
let follow: ReturnType<typeof vi.fn>;
let heard: ReturnType<typeof vi.fn<() => void>>;

const stage = (): HTMLSelectElement => need<HTMLSelectElement>(document.body, '#erp-workflow-stage');

async function openOrder(order: OrderHold): Promise<void> {
  openPage(PAGE);
  stage().value = order.stage;
  server.on(`GET ${URL}`, () => json({ success: true, data: order }));
  heard = vi.fn<() => void>();
  stage().addEventListener('change', heard);
  await runMain();
}

/** 문서에 한 번만 거는 스크립트라 시험마다 새로 읽고, 앞 시험이 건 듣기는 뗀다. */
async function runMain(): Promise<void> {
  vi.resetModules();
  const add = vi.spyOn(document, 'addEventListener');
  await import('../../../frontend/order_hold/main');
  const added = [...add.mock.calls];
  add.mockRestore();
  onTestFinished(() => { for (const [type, listener, options] of added) document.removeEventListener(type, listener as EventListener, options); });
  await settled();
}

beforeEach(() => {
  server = startServer();
  follow = vi.fn();
  page.erpFollowRecordVersion = follow;
  page.FOMS_STAGE_OVERRIDE = { noteServerStage: vi.fn() };
  page.fomsErpAutosave = { hasUnsavedEdits: () => false, recaptureBaseline: vi.fn() };
  page.__erpLastStructuredData = {
    workflow: { stage: 'PRODUCTION' }, schedule: { construction: { date: '2027-01-15', time: '오전' } },
    items: [{ uid: 'a', construction_date: '2027-01-15' }, { uid: 'b', construction_date: '2027-01-15' }],
  };
});

describe('주문 화면의 보류 자리', () => {
  it('보류하면 새로 읽지 않고 그 자리와 번호, 시공일 칸만 바꾼다', async () => {
    await openOrder(anOrder());
    expect(textOf(document.body, '[data-hold-button]')).toBe('보류');
    expect(need(document.body, '[data-hold-now]').hidden).toBe(true);
    need(document.body, '[data-hold-do]').click();
    await settled();
    pickReason('고객이 시공을 미룸');
    pick('#hd-chk', '2027-01-05');
    server.on(`POST ${URL}`, () => json({ success: true, data: anOrder({ version: 5, hold: HOLD, construction: { date: '', can_clear: false, why_not_clear: '', can_set: true } }) }));
    server.on('GET /api/orders/7/structured', () => json({ success: true, structured_data: { schedule: { construction: { date: null } }, items: [{ uid: 'a', construction_date: '' }, { uid: 'b', construction_date: '' }] } }));
    await press('ok');
    expect(textOf(document.body, '[data-hold-button]')).toBe('보류 풀기');
    expect(textOf(document.body, '[data-hold-mark]')).toBe('보류');
    expect(textOf(document.body, '[data-hold-now]')).toContain('자재가 안 들어옴3일째');
    expect(follow).toHaveBeenCalledWith(7, { base_mutation_version: 3, mutation_version: 5 });
    const dates = [...document.querySelectorAll<HTMLInputElement>('#erp-construction-date, [data-erp]')].map((input) => input.value);
    expect(dates).toEqual(['', '', '2027-01-30']); // 직원이 고치던 제품 날짜는 그대로 둔다
    expect(page.__erpLastStructuredData).toMatchObject({ schedule: { construction: { date: '', time: '오전' } } });
    expect(need<HTMLTextAreaElement>(document.body, '#memo').value).toBe('적던 글');
  });

  it('바꿀 수 없는 사람에게는 단추를 그리지 않는다', async () => {
    await openOrder(anOrder({ hold: HOLD, can_change: false }));
    expect(textOf(document.body, '[data-hold-mark]')).toBe('보류');
    expect(document.querySelector('[data-hold-do]')).toBeNull();
  });
});

describe('협력사 주문 화면', () => {
  // 휴대폰 머리와 PC 머리가 한 문서에 함께 있고 하나는 숨어 있다.
  const head = (name: string): string => `<div class="${name}" data-hold-order="7"><span data-hold-mark hidden></span><div data-hold-now hidden></div><span data-hold-button hidden></span></div>`;
  const PARTNER_URL = '/api/partner/orders/7/hold';

  it('두 머리를 똑같이 채우고, 보이는 단추로 돌아온다. 주문을 다시 읽지 않는다', async () => {
    const order = anOrder();
    openPage(`${head('phone')}${head('pc')}`, 'partner');
    server.on(`GET ${PARTNER_URL}`, () => json({ success: true, data: order }));
    vi.spyOn(Element.prototype, 'getClientRects').mockImplementation(function seen(this: Element) {
      return (this.closest('.phone') ? [] : [{}]) as unknown as DOMRectList;
    });
    await runMain();
    expect(document.querySelectorAll('[data-hold-do="hold"]')).toHaveLength(2);
    need(document.body, '.pc [data-hold-do]').click();
    await settled();
    pickReason('고객이 시공을 미룸');
    pick('#hd-chk', '2027-01-05');
    server.on(`POST ${PARTNER_URL}`, () => json({ success: true, data: anOrder({ version: 5, hold: HOLD, construction: { ...order.construction, date: '' } }) }));
    await press('ok');
    for (const name of ['.phone', '.pc']) {
      expect(textOf(document.body, `${name} [data-hold-button]`)).toBe('보류 풀기');
      expect(textOf(document.body, `${name} [data-hold-now]`)).toContain('자재가 안 들어옴');
    }
    expect(document.activeElement).toBe(need(document.body, '.pc [data-hold-do]'));
    expect(server.sentTo('GET /api/orders/7/structured')).toEqual([]);
  });
});

describe('본공정 단계', () => {
  const choose = (value: string): void => {
    stage().value = value;
    stage().dispatchEvent(new Event('change', { bubbles: true }));
  };

  it('보류하지 않은 주문이나 바로 다음이 아닌 단계는 하던 대로 둔다', async () => {
    await openOrder(anOrder());
    choose('CONSTRUCTION');
    expect([dialog(), stage().value, heard.mock.calls.length]).toEqual([null, 'CONSTRUCTION', 1]);
    await openOrder(anOrder({ hold: HOLD }));
    choose('CS');
    expect([dialog(), stage().value, heard.mock.calls.length]).toEqual([null, 'CS', 1]);
  });

  it('보류한 주문은 칸을 되돌리고 물은 뒤, 고르면 실제로 넘긴다', async () => {
    await openOrder(anOrder({ hold: HOLD }));
    choose('CONSTRUCTION');
    expect([stage().value, heard.mock.calls.length]).toEqual(['PRODUCTION', 0]);
    server.on('POST /api/update_order_status', () => {
      server.on(`GET ${URL}`, () => json({ success: true, data: anOrder({ version: 4, stage: 'CONSTRUCTION' }) }));
      return json({ success: true });
    });
    await press('release');
    expect(server.sentTo('POST /api/update_order_status')[0]?.body).toEqual({ order_id: 7, status: 'CONSTRUCTION', hold_choice: 'release' });
    expect(stage().value).toBe('CONSTRUCTION');
    expect((page.FOMS_STAGE_OVERRIDE as { noteServerStage: unknown }).noteServerStage).toHaveBeenCalledWith('CONSTRUCTION');
    expect(follow).toHaveBeenCalledWith(7, { base_mutation_version: 3, mutation_version: 4 });
    expect(textOf(document.body, '.hd-toast')).toBe('보류를 풀고 ‘시공’ 단계로 넘겼습니다.');
    expect(textOf(document.body, '[data-hold-button]')).toBe('보류');
  });

  it('전용 단추로만 넘기는 고객컨펌에서는 묻지 않는다', async () => {
    await openOrder(anOrder({ hold: HOLD, stage: 'CONFIRM' }));
    choose('PRODUCTION');
    expect([dialog(), stage().value, heard.mock.calls.length]).toEqual([null, 'PRODUCTION', 1]);
  });

  it('CS 는 완료 주소로 보낸다', async () => {
    await openOrder(anOrder({ hold: HOLD, stage: 'CS' }));
    choose('COMPLETED');
    server.on('POST /api/orders/7/cs/complete', () => json({ success: true }));
    await press('release');
    expect(server.sentTo('POST /api/orders/7/cs/complete')[0]?.body).toEqual({ hold_choice: 'release' });
    expect(stage().value).toBe('COMPLETED');
  });

  it('서버가 막으면 까닭을 창 안에 보이고 단계는 그대로다', async () => {
    await openOrder(anOrder({ hold: HOLD }));
    choose('CONSTRUCTION');
    server.on('POST /api/update_order_status', () => json({ success: false, message: '검수까지 끝나지 않았습니다.' }, 409));
    await press('keep');
    expect(textOf(document.body, '.hd-err')).toBe('검수까지 끝나지 않았습니다.');
    expect(stage().value).toBe('PRODUCTION');
    expect(follow).not.toHaveBeenCalled();
  });
});
