import { beforeEach, describe, expect, it, vi } from 'vitest';
import { openHold, type Asker } from '../../../frontend/order_hold/dialog/open';
import type { OrderHold } from '../../../frontend/order_hold/lib/types';
import { need, settled, textOf } from '../support/screen';
import { delayed, json, startServer, type Server } from '../support/server';
import { anOrder, dialog, HOLD, key, openPage, pick, pickReason, press } from './scene';

const URL = '/api/orders/7/hold';

let server: Server;
let asker: { [Name in keyof Required<Asker>]: ReturnType<typeof vi.fn<Required<Asker>[Name]>> };

beforeEach(() => {
  server = startServer();
  asker = { returnTo: vi.fn(() => null), onSaved: vi.fn(), onClosed: vi.fn() };
});

async function open(saving: 'hold' | 'free', order: OrderHold, side = 'staff'): Promise<void> {
  openPage('<button id="opener">보류</button>', side);
  server.on(`GET ${side === 'partner' ? '/api/partner/orders/7/hold' : URL}`, () => json({ success: true, data: order }));
  asker.returnTo.mockImplementation(() => document.getElementById('opener'));
  await openHold(saving, 7, asker);
  // happy-dom 은 처음부터 골라 둔 항목(selected)을 따르지 않는다. 브라우저처럼 1주 뒤가 골라진 채로 시작한다.
  if (document.querySelector('#hd-chk')) pick('#hd-chk', '2027-01-05');
}

const okButton = (): HTMLButtonElement => need<HTMLButtonElement>(document.body, '[data-press="ok"]');
const isHidden = (selector: string): boolean => need(document.body, selector).hasAttribute('hidden');
const value = (selector: string): string => need<HTMLInputElement>(document.body, selector).value;
const savedWords = (): string | undefined => asker.onSaved.mock.calls[0]?.[1];

describe('보류하기', () => {
  it('까닭을 골라야 누를 수 있고, 까닭에 맞는 담당과 시공일을 골라 준다', async () => {
    await open('hold', anOrder());
    expect(textOf(document.body, '.hd-dlg__h')).toContain('홍길동 #7 신발장, 화장대');
    expect(okButton().disabled).toBe(true);
    pickReason('고객이 시공을 미룸');
    expect([value('#hd-team'), value('#hd-c'), okButton().disabled]).toEqual(['team:SALES', 'clear', false]);
    server.on(`POST ${URL}`, () => json({ success: true, data: anOrder({ hold: HOLD, version: 4 }) }));
    await press('ok');
    expect(server.sentTo(`POST ${URL}`)[0]?.body).toEqual({
      version: 3, reason: '고객이 시공을 미룸', owner: { kind: 'team', id: 'SALES' }, check_date: '2027-01-05', memo: '', construction: 'clear',
    });
    expect(savedWords()).toBe('보류했습니다. 1/5(화)에 다시 알려 드립니다.');
    expect(dialog()).toBeNull();
    expect(asker.onClosed).not.toHaveBeenCalled();
  });

  it('일부 제품만 멈추면 시공일을 건드리지 않는다', async () => {
    await open('hold', anOrder());
    pickReason('고객이 시공을 미룸');
    pick('[value="b"]', false);
    expect(isHidden('#hd-c-row')).toBe(true);
    expect(textOf(document.body, '#hd-note')).toBe('나머지 제품은 그대로 진행하고, 늦음 경보도 그대로 뜹니다. 공장에도 바로 알립니다.');
    server.on(`POST ${URL}`, () => json({ success: true, data: anOrder({ hold: HOLD }) }));
    await press('ok');
    expect(server.sentTo(`POST ${URL}`)[0]?.body).toMatchObject({ items: ['a'], construction: 'keep' });
    expect(savedWords()).toBe('신발장만 보류했습니다. 1/5(화)에 다시 알려 드립니다.');
  });

  it('제품을 하나도 고르지 않거나, 직접 적을 까닭과 날짜가 비면 누를 수 없다', async () => {
    await open('hold', anOrder());
    pickReason('직접 적기');
    expect(document.activeElement?.id).toBe('hd-etc');
    expect(okButton().disabled).toBe(true);
    pick('#hd-etc', '문짝 색을 다시 고름');
    expect(okButton().disabled).toBe(false);
    pick('#hd-chk', 'pick');
    expect([isHidden('#hd-pick'), okButton().disabled]).toEqual([false, true]);
    pick('#hd-day', '2026-12-29');
    expect(okButton().disabled).toBe(true);
    pick('#hd-day', '2027-02-01');
    expect(okButton().disabled).toBe(false);
    pick('[value="a"]', false);
    pick('[value="b"]', false);
    expect(okButton().disabled).toBe(true);
    expect(textOf(document.body, '#hd-note')).toBe('멈출 제품을 하나 이상 골라 주세요.');
  });

  it('시공일을 미정으로 바꿀 수 없으면 그 까닭을 적고, 시공일이 지났으면 그 줄을 그리지 않는다', async () => {
    const whyNot = '제품마다 시공일이 달라 한꺼번에 미정으로 바꿀 수 없습니다.';
    await open('hold', anOrder({ construction: { date: '2027-01-15', can_clear: false, why_not_clear: whyNot, can_set: true } }));
    expect(textOf(document.body, '#hd-c-row')).toBe(`시공일 1/15(금)${whyNot}`);
    await open('hold', anOrder({ construction: { date: '2026-12-20', can_clear: false, why_not_clear: '시공일이 이미 지났습니다.', can_set: true } }));
    expect(document.querySelector('#hd-c-row')).toBeNull();
  });

  it('여러 번 눌러도 한 번만 보내고, 보내는 동안에는 닫히지 않는다', async () => {
    await open('hold', anOrder());
    pickReason('자재가 안 들어옴');
    const late = delayed();
    server.on(`POST ${URL}`, () => late.reply);
    await press('ok');
    await press('ok');
    key('Escape');
    expect(dialog()).not.toBeNull();
    late.send(json({ success: false, error: '고를 수 없는 확인 담당입니다. 다시 골라 주세요.' }, 400));
    await settled();
    expect(server.sentTo(`POST ${URL}`)).toHaveLength(1);
    expect(textOf(document.body, '.hd-err')).toBe('고를 수 없는 확인 담당입니다. 다시 골라 주세요.');
    await press('ok');
    expect(server.sentTo(`POST ${URL}`)).toHaveLength(2);
  });

  it('그사이 주문이 바뀌었으면 고른 것을 살려 최신 내용으로 다시 그리고 알린다', async () => {
    await open('hold', anOrder());
    pickReason('고객이 시공을 미룸');
    pick('#hd-memo', '문짝 색 확인');
    pick('#hd-c', 'keep');
    server.on(`POST ${URL}`, () => json({ success: false, code: 'HOLD_CHANGED', error: '다른 사람이 먼저 주문을 바꿨습니다.', data: anOrder({ version: 9, product: '신발장' }) }, 409));
    await press('ok');
    expect(textOf(document.body, '.hd-err')).toBe('다른 사람이 먼저 주문을 바꿨습니다.');
    expect(textOf(document.body, '.hd-dlg__h')).toContain('홍길동 #7 신발장');
    expect(value('#hd-memo')).toBe('문짝 색 확인');
    expect(okButton().disabled).toBe(false);
    await press('ok');
    expect(server.sentTo(`POST ${URL}`)[1]?.body).toMatchObject({ version: 9, reason: '고객이 시공을 미룸', memo: '문짝 색 확인', construction: 'keep' });
  });

  it('다른 사람이 먼저 보류했으면 보류 풀기 창으로 바꿔 보여 준다', async () => {
    await open('hold', anOrder({ hold: HOLD }));
    expect(textOf(document.body, 'h2')).toBe('보류를 풀까요?');
    expect(textOf(document.body, '.hd-err')).toBe('다른 사람이 먼저 보류했습니다.');
  });

  it('보류할 수 없는 주문이면 창 대신 까닭을 알린다', async () => {
    await open('hold', anOrder({ stage: '', can_hold: false }));
    expect(dialog()).toBeNull();
    expect(textOf(document.body, '.hd-toast')).toBe('완료한 주문은 보류할 수 없습니다.');
    expect(asker.onClosed).toHaveBeenCalledOnce();
  });
});

describe('보류 풀기와 더 기다리기', () => {
  it('바꾸지 않은 시공일은 보내지 않고, 제품을 모두 풀면 단계부터 이어서 한다고 알린다', async () => {
    await open('free', anOrder({ hold: HOLD }));
    expect(textOf(document.body, '.hd-dlg__now')).toBe('자재가 안 들어옴3일째생산팀이 1/5(화)에 다시 확인합니다');
    expect(textOf(document.body, '.hd-note')).toBe('풀면 생산 단계부터 이어서 하고, 생산팀에 알립니다.');
    server.on(`POST ${URL}/release`, () => json({ success: true, data: anOrder() }));
    await press('ok');
    expect(server.sentTo(`POST ${URL}/release`)[0]?.body).toEqual({ version: 3 });
    expect(savedWords()).toBe('보류를 풀었습니다. 생산 단계부터 이어서 합니다.');
  });

  it('일부만 풀면 푸는 제품의 시공일을 정하고 나머지는 계속 멈춘다', async () => {
    await open('free', anOrder({ hold: HOLD }));
    pick('[value="b"]', false);
    expect(textOf(document.body, '[for="hd-c"]')).toBe('신발장 시공일');
    pick('#hd-c', '2027-01-20');
    server.on(`POST ${URL}/release`, () => json({ success: true, data: anOrder({ hold: HOLD }) }));
    await press('ok');
    expect(server.sentTo(`POST ${URL}/release`)[0]?.body).toEqual({ version: 3, items: ['a'], construction_date: '2027-01-20' });
    expect(savedWords()).toBe('신발장 보류를 풀었습니다. 화장대만 계속 멈춥니다.');
  });

  it.each([
    [{ hold: { ...HOLD, was_construction_date: '2027-01-15' } }, '보류하기 전 시공일은 1/15(금)이었습니다.'],
    [{ hold: HOLD, construction: { date: '2026-12-28', can_clear: false, why_not_clear: '', can_set: true } }, '시공일이 이미 지났습니다.'],
    [{ hold: HOLD, construction: { date: '2027-01-05', can_clear: true, why_not_clear: '', can_set: true } }, '시공일까지 7일 남았습니다.'],
    [{ hold: HOLD, construction: { date: '2026-12-29', can_clear: true, why_not_clear: '', can_set: true } }, '시공일이 오늘입니다.'],
  ])('시공일을 다시 봐야 하면 먼저 알린다 (%#)', async (more, text) => {
    await open('free', anOrder(more));
    expect(textOf(document.body, '.hd-note')).toBe(`${text} 풀면 생산 단계부터 이어서 하고, 생산팀에 알립니다.`);
  });

  it('더 기다리기를 누르면 같은 자리에서 날을 다시 고른다', async () => {
    await open('free', anOrder({ hold: { ...HOLD, memo: '몸통 자재' } }));
    await press('more');
    expect([textOf(document.body, 'h2'), value('#hd-memo')]).toEqual(['언제 다시 확인할까요?', '몸통 자재']);
    pick('#hd-chk', '2027-01-12');
    server.on(`PATCH ${URL}`, () => json({ success: true, data: anOrder({ hold: HOLD }) }));
    await press('ok');
    expect(server.sentTo(`PATCH ${URL}`)[0]?.body).toEqual({ version: 3, check_date: '2027-01-12', memo: '몸통 자재', items: ['a', 'b'] });
    expect(savedWords()).toBe('1/12(화)까지 더 기다립니다.');
  });

  it('까닭도 담당도 모르는 옛 보류를 그린다', async () => {
    await open('free', anOrder({ hold: { ...HOLD, reason: '', owner: null, check_date: '', held_on: '', days: 0 } }));
    expect(textOf(document.body, '.hd-dlg__now')).toBe('까닭 없음');
  });

  it('이미 풀린 주문이면 알리고 화면을 맞춘다', async () => {
    await open('free', anOrder());
    expect(dialog()).toBeNull();
    expect(savedWords()).toBe('다른 사람이 이미 보류를 풀었습니다.');
  });

  it('협력사는 자기 주소로 희망 시공일을 보낸다', async () => {
    await open('free', anOrder({ hold: HOLD, stage_name: '생산 중', stage_team: '본사' }), 'partner');
    expect(textOf(document.body, '.hd-note')).toBe('풀면 멈췄던 단계부터 이어서 하고, 본사에 알립니다.');
    pick('#hd-c', '2027-01-20');
    server.on('POST /api/partner/orders/7/hold/release', () => json({ success: true, data: anOrder() }));
    await press('ok');
    expect(server.sentTo('POST /api/partner/orders/7/hold/release')[0]?.body).toEqual({ version: 3, wish_date: '2027-01-20' });
  });
});

describe('창', () => {
  it('Esc 나 바깥을 눌러 닫으면 연 단추로 돌아간다', async () => {
    await open('hold', anOrder());
    const seen = vi.fn();
    document.body.addEventListener('keydown', seen);
    key('Escape');
    expect(dialog()).toBeNull();
    expect(seen).not.toHaveBeenCalled();
    expect(document.activeElement?.id).toBe('opener');
    await openHold('hold', 7, asker);
    need(document.body, '.hd-ov').click();
    expect(dialog()).toBeNull();
    expect(asker.onClosed).toHaveBeenCalledTimes(2);
  });

  it('뒤에 떠 있는 창이 누름과 초점을 받지 못한다', async () => {
    await open('hold', anOrder());
    const seen = vi.fn();
    for (const type of ['click', 'focusin', 'input', 'change', 'mousedown']) document.body.addEventListener(type, seen);
    need(document.body, '#hd-memo').dispatchEvent(new Event('change', { bubbles: true }));
    need(document.body, '#hd-memo').focus();
    need(document.body, '.hd-dlg').click();
    expect(seen).not.toHaveBeenCalled();
  });

  it('인터넷이 끊기면 알리고 다시 누를 수 있다', async () => {
    openPage();
    server.on(`GET ${URL}`, () => { throw new TypeError('Failed to fetch'); });
    await openHold('hold', 7, asker);
    expect(textOf(document.body, '.hd-toast')).toContain('인터넷 연결이 끊겨');
    server.on(`GET ${URL}`, () => json({ success: true, data: anOrder() }));
    await openHold('hold', 7, asker);
    expect(dialog()).not.toBeNull();
  });
});
