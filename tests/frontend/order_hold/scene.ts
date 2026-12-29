/** 보류 시험이 함께 쓰는 가짜 주문과 화면. */
import { onTestFinished, vi } from 'vitest';
import type { Hold, OrderHold, Question } from '../../../frontend/order_hold/lib/types';
import { need, settled } from '../support/screen';

/** 화요일. 이 날을 오늘로 두고 시험한다. */
export const TODAY = '2026-12-29';

const PRODUCTION = { kind: 'team', id: 'PRODUCTION', name: '생산팀' };
const SALES = { kind: 'team', id: 'SALES', name: '영업팀' };

export const HOLD: Hold = {
  scope: 'all', reason: '자재가 안 들어옴', owner: PRODUCTION, check_date: '2027-01-05', held_on: '2026-12-26', days: 3,
  items: [], was_construction_date: '', memo: '',
};

export function anOrder(more: Partial<OrderHold> = {}): OrderHold {
  return {
    order_id: 7, customer_name: '홍길동', product: '신발장, 화장대', version: 3, stage: 'PRODUCTION', stage_name: '생산', stage_team: '생산팀',
    hold: null, can_hold: more.hold === undefined || more.hold === null, can_change: !!more.hold,
    reasons: [{ text: '자재가 안 들어옴', owner: PRODUCTION, clears_date: false }, { text: '고객이 시공을 미룸', owner: SALES, clears_date: true }],
    owners: [PRODUCTION, SALES],
    items: [{ ref: 'a', name: '신발장', held: !!more.hold, construction_date: '2027-01-15' }, { ref: 'b', name: '화장대', held: !!more.hold, construction_date: '2027-01-15' }],
    check_date: '2027-01-05', construction: { date: '2027-01-15', can_clear: true, why_not_clear: '', can_set: true }, ...more,
  };
}

export function aQuestion(more: Partial<Question> = {}): Question {
  return {
    order_id: 7, customer_name: '홍길동', product: '신발장', stage: 'PRODUCTION', hold: HOLD, can_release: true,
    next_stage: 'CONSTRUCTION', next_stage_name: '시공', completes: false, ...more,
  };
}

export const asked = (question: Question): object => ({ success: false, code: 'HOLD_CONFIRM', error: '보류 중입니다.', message: '보류 중입니다.', data: question });

/** 보류를 켠 화면을 만들고, 시험이 끝나면 비운다. */
export function openPage(body = '', side = 'staff'): void {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(`${TODAY}T03:00:00Z`) });
  document.body.innerHTML = `<div id="order-hold-root" data-side="${side}" data-api="${side === 'partner' ? '/api/partner/orders/' : '/api/orders/'}"></div>${body}`;
  sessionStorage.clear();
  onTestFinished(() => {
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    document.body.innerHTML = '';
    vi.useRealTimers();
  });
}

export const dialog = (): HTMLElement | null => document.querySelector('.hd-dlg');

export function press(name: string): Promise<void> {
  need(document.body, `[data-press="${name}"]`).click();
  return settled();
}

export function pick(selector: string, value: string | boolean): void {
  const field = need<HTMLInputElement>(document.body, selector);
  if (typeof value === 'boolean') field.checked = value;
  else field.value = value;
  field.dispatchEvent(new Event('input', { bubbles: true }));
}

export const pickReason = (text: string): void => pick(`[name="hd-why"][value="${text}"]`, true);

export function key(name: string, more: KeyboardEventInit = {}): KeyboardEvent {
  const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true, ...more });
  (document.activeElement ?? document.body).dispatchEvent(event);
  return event;
}
