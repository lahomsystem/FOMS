/** 화면 전체를 옛 스크립트와 새 입구로 각각 켜 같은 요청 · 같은 화면인지 견준다. 옛 코드를 지울 때 함께 지운다. */
import { afterEach, describe, expect, it } from 'vitest';
import { INBOX as erpInbox } from './inbox-erp-screen';
import { card, close, linkCard, nameCard, open, q, qa, type Options, type Screen } from './inbox-main-screen';

afterEach(close);

async function both(options: Options, act: (screen: Screen) => Promise<void> = async () => {}) {
  const seen = [];
  for (const side of ['old', 'new'] as const) {
    const screen = await open({ ...options, side });
    const first = { ...screen.snap(), ready: screen.ready };
    await act(screen);
    seen.push({ first, after: screen.snap() });
  }
  expect(seen[1]).toEqual(seen[0]);
  return seen[1]!;
}

const confirmCard = card(3, 'content', {}, { grade: 'B', confirm: { field: 'name', value: '새 이름' } });
const CARDS = [card(1, 'content'), card(2, 'decide', {}, { phone_ok: false }), confirmCard, nameCard(4), linkCard(5),
  card(6, 'content', {}, { phone_ok: false, base: { changed: true, current: 2 } })];

describe('첫 화면과 묶음', () => {
  it('묶음을 열고 · 닫고 · 길잡이로 옮기고 · 보류하고 · 거절하고 · 승인한다', async () => {
    const got = await both({ cards: CARDS }, async (screen) => {
      await screen.click('[data-ds-bin-open="content"]');
      await screen.click('[data-card-id="c1"] [data-ds-act="edit"]');
      await screen.click('[data-card-id="c3"] [data-ds-act="reject"]');
      await screen.click('[data-card-id="c3"] [data-reject-code]');
      await screen.click('[data-card-id="c1"] [data-ds-act="later"]');
      await screen.click('[data-ds-inbox-bin-nav="later"]');
      await screen.click('[data-ds-inbox-back]');
      await screen.click('[data-ds-inbox-bin-nav="decide"]');
      await screen.click('[data-ds-nav="inbox"]');
      await screen.click('[data-ds-bin-open="content"]');
      q<HTMLInputElement>('[data-card-id="c3"] [data-ds-confirm]').checked = true;
      await screen.fire('[data-card-id="c3"] [data-ds-confirm]', 'change');
      await screen.click('[data-card-id="c3"] [data-ds-act="apply"]');
    });
    expect(got.after.sent.some((s) => s.method === 'POST')).toBe(true);
  });

  it('모두 승인 — 확인 창에서 취소하면 안 보내고, 다시 눌러 확인하면 보낸다', async () => {
    const got = await both({ cards: [card(1, 'content'), card(2, 'content')], confirm: [false, true] }, async (screen) => {
      await screen.click('[data-ds-inbox-bulk]');
      await screen.click('[data-ds-inbox-bulk]');
    });
    expect(got.after.confirms).toHaveLength(2);
    expect(got.after.sent.some((s) => s.method === 'POST')).toBe(true);
  });

  it('① 표 — 줄을 골라 승인한다', async () => {
    const got = await both({ cards: [nameCard(1), nameCard(2)], search: '?tab=inbox&bin=names', confirm: [true] }, async (screen) => {
      q<HTMLInputElement>('[data-ds-row-check]').checked = true;
      await screen.click('[data-ds-table-apply]');
    });
    expect(got.after.sent.some((s) => s.method === 'POST')).toBe(true);
  });

  it('카드가 하나도 없다', async () => { await both({ cards: [] }); });

  it('읽기가 실패하면 그 글을 보인다', async () => {
    const got = await both({ replies: { 'GET /api/brain/inbox': { success: false, error: '지금은 안 돼요' } } });
    expect(got.after.html).toContain('지금은 안 돼요');
  });

  it('Esc 로 옆 창을 닫는다', async () => {
    await both({ cards: CARDS }, async () => {
      q('[data-ds-inbox-aside]').hidden = false;
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    });
  });
});

describe('폰', () => {
  it('펼치고 · PC 목록을 열고 · 승인하고 · 폭을 넓힌다', async () => {
    const got = await both({ cards: CARDS, phone: true }, async (screen) => {
      await screen.click('[data-ds-phone-list] [data-ds-phone-toggle]');
      await screen.click('[data-ds-phone-pc-toggle]');
      await screen.click('[data-ds-phone-list] [data-ds-act="apply"]');
      await screen.setPhone(false);
    });
    expect(got.after.sent.some((s) => s.method === 'POST')).toBe(true);
  });
});

describe('질문 카드', () => {
  const ask = { question: '합성 질문일까요?', yes: { act: 'pick', pick: 'this', label: '예' }, unsure: true, chain: [], edit: null,
    no: { act: 'reject', pick: null, reasons: ['합성 까닭 하나', '합성 까닭 둘'] } };

  it('모르겠음 · 아니요 · 예, 그리고 되돌리기', async () => {
    const cards = [1, 2, 3].map((n) => linkCard(n, { ask }));
    const got = await both({ cards, search: '?tab=inbox&bin=rules' }, async (screen) => {
      await screen.click(qa('[data-card-id="c1"] [data-ds-ask-row] button')[2]!);
      await screen.click(qa('[data-card-id="c2"] [data-ds-ask-row] button')[1]!);
      await screen.click('[data-card-id="c2"] [data-ds-act="ask-reason"]');
      await screen.click(qa('[data-card-id="c3"] [data-ds-ask-row] button')[0]!);
      await screen.click('[data-ds-inbox-undo-do]');
    });
    expect(got.after.sent.filter((s) => s.method === 'POST').length).toBeGreaterThanOrEqual(3);
  });
});

describe('AI 업무 제안이 켜진 화면', () => {
  it('두 목록을 같은 차례로 읽고 수를 함께 센다', async () => {
    const replies = { 'GET /api/erp-actions/inbox': { success: true, data: erpInbox } };
    const got = await both({ erp: true, cards: [card(1, 'content')], replies });
    expect(got.first.sent.map((s) => s.url)).toContain('/api/erp-actions/inbox');
    expect(got.first.html).toContain('할 일 11');
  });
});

describe('다른 보기', () => {
  it.each(['recheck', 'releases', 'requests', 'learned'] as const)('%s — 같은 요청을 같은 차례로 보낸다', async (view) => {
    const got = await both({ view, search: '?tab=' + view, cards: [card(1, 'content')] });
    expect(got.first.sent.length).toBeGreaterThan(1);
    expect(got.first.ready).toEqual([{ view }]);
  });
});
