/** 승인 대기 화면에 AI 업무 제안을 함께 켰을 때 — 숫자 띠 · 폰 목록 · 업무 제안만 보는 사람. */
import { afterEach, describe, expect, it } from 'vitest';
import { INBOX as erpInbox } from './inbox-erp-screen';
import { card, close, open, qa, shown, text, type Options } from './inbox-main-screen';

afterEach(close);

const ERP: Options = { erp: true, replies: { 'GET /api/erp-actions/inbox': { success: true, data: erpInbox } } };
const cards = (sel: string): (string | null)[] => qa(sel + ' [data-erp-card]').filter((n) => shown(n))
  .map((n) => n.getAttribute('data-erp-card'));
const strip = () => [shown('[data-ds-inbox-stat-box="actions"]'), text('[data-ds-inbox-stat="actions"]'),
  text('[data-ds-inbox-stat="today"]')];

describe('AI 업무 제안과 함께', () => {
  it('지식 목록을 먼저 읽고 숫자 띠에 제안 수를 더한다', async () => {
    const screen = await open(ERP);
    expect(screen.sent.map((s) => s.url)).toEqual(['/api/brain/inbox', '/api/erp-actions/inbox']);
    expect(cards('[data-erp-cards]')).toEqual(['11', '12', '13']);
    expect(strip()).toEqual([true, '4', '4']);
    expect(shown('[data-ds-inbox-aside]')).toBe(false);
  });

  it('폰에서는 승인할 수 있는 제안이 폰 목록 맨 앞에 오고 나머지는 PC 목록으로 간다', async () => {
    await open({ ...ERP, phone: true, cards: [card(1, 'content')] });
    const list = qa('[data-ds-phone-list] > *');
    expect(list.map((n) => [n.getAttribute('data-erp-card') || n.getAttribute('data-card-id'),
      !!n.querySelector('[data-erp-act="approve"], [data-ds-act="apply"]')]))
      .toEqual([['11', true], ['12', true], ['14', true], ['c1', true]]);
    expect(qa('[data-ds-phone-pc-list] [data-erp-card]').map((n) => n.getAttribute('data-erp-card'))).toEqual(['13']);
    expect(text('[data-ds-phone-count]')).toBe('4');
  });

  it('업무 제안만 보는 사람은 업무 제안 주소만 읽는다', async () => {
    const screen = await open({ ...ERP, actionsOnly: true });
    expect(screen.sent.map((s) => s.url)).toEqual(['/api/erp-actions/inbox']);
    expect(cards('[data-erp-cards]')).toEqual(['11', '12', '13']);
    expect(strip()).toEqual([true, '4', '4']);
  });
});
