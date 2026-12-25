/** 승인 대기 'AI 업무 제안' — 옛 화면 시험(파이썬이 node 로 돌리던 것)을 새 코드에 옮긴 것. */
import { afterEach, describe, expect, it } from 'vitest';
import { API, CARDS, card, close, decision, detail, INBOX, inboxRoute, no, ok, open, propose, q, qa, text,
  type Screen } from './inbox-erp-screen';

const ids = (sel: string): (string | null)[] => qa(`${sel} [data-erp-card]`).map((n) => n.getAttribute('data-erp-card'));
const buttons = (): (string | null)[] => qa('[data-erp-aside] button').filter((n) => !n.closest('[hidden]')).map((n) => n.textContent);
const posts = (s: Screen): unknown[][] => s.calls.filter((c) => c[0] === 'POST').map((c) => c.slice(1));
const detailRoute = (extra: object = {}) => ({ ...inboxRoute(), ...propose(11, ok(detail(CARDS[0]!, extra))) });
const executed = (message: string) => ok({ status: 'executed', message, result: {} });
const approval = (n: number) => decision(n, 'approve', executed('실행했어요.'));
const openCard = (s: Screen, n: number) => s.click(`[data-erp-card="${n}"] [data-erp-act="open"]`);
const NOTICE_FIRST = '승인하면 고객에게 알림톡이 나갑니다. 내용을 확인한 뒤 승인해 주세요.';

afterEach(close);

describe('목록과 결정', () => {
  it('PC 카드는 셋까지, 더 보기 · 수 · 거르기 · 바로가기 카드', async () => {
    const s = await open();
    expect(ids('[data-erp-cards]')).toEqual(['11', '12', '13']);
    expect([text('[data-erp-rest]'), text('[data-erp-more-text]'), text('[data-erp-count]')])
      .toEqual(['4건 중 3건을 보고 있습니다. 남은 제안: 상담 AI 1건', '1건 더 보기', '4']);
    expect(['cs', 'schedule', 'ops'].map((k) => text(`[data-erp-agent-count="${k}"]`))).toEqual(['2', '1', '1']);
    expect(s.counts).toEqual([['actions', 4], ['snoozed', 1]]);
    expect(text('[data-erp-card="11"]').startsWith('일정 AI할 일 11 — #11 없음 → 11-21(토) 오전01-01근거상담 · 토요일 원함주문 #11')).toBe(true);
    expect(text('[data-erp-card="11"]').endsWith('시공 날없음에서11-21(토) 오전승인자세히거절날짜가 틀림손님 말을 잘못 읽음팀 자리 없음이미 처리함그 밖')).toBe(true);
    const link = q('[data-erp-card="13"] a.f-btn-primary');
    expect([link.textContent, link.getAttribute('href')]).toEqual(['주문에서 처리', '/erp/orders/13']);
    expect(qa('[data-erp-card="13"] [data-erp-act="approve"]')).toEqual([]);
    expect(s.calls).toEqual([['GET', `${API}/inbox`]]);
    await s.click('[data-erp-act="more"]');
    expect(ids('[data-erp-cards]')).toEqual(['11', '12', '13', '14']);
    await s.click('[data-erp-agent-nav="cs"]');
    expect(ids('[data-erp-cards]')).toEqual(['12', '14']);
    expect(q('[data-erp-agent-nav="cs"]').classList.contains('is-selected')).toBe(true);
  });

  it('옆 창에서 승인 — 주문이 바뀌면 새 카드로, 다시 누르면 처리', async () => {
    const changed = detail(CARDS[0]!, { base_version: 4, title: '할 일 11 — #11 11-20(금) 오후 → 11-21(토) 오전', base_changed: true });
    const s = await open({ routes: { ...detailRoute(), ...decision(11, 'approve',
      no(409, '제안을 만든 뒤 주문이 바뀌었어요.', { code: 'ACTION_BASE_CHANGED', card: changed }), executed('시공일을 잡았어요.')) } });
    await openCard(s, 11);
    const look = text('[data-erp-aside]');
    expect(look.startsWith('일정 AI제안 내용AI 업무 제안: 할 일 11신규할 일 11 — #11 없음 → 11-21(토) 오전'
      + '2030-01-01 09:14, 손님 상담에서 나옴이유손님이 토요일 오전이 좋다고 했어요.근거')).toBe(true);
    expect(look).toContain('일정 AI의 할 일 11 2주 승인율88%');
    expect(qa('[data-erp-aside] tbody tr').map((n) => n.textContent)).toEqual(['시공 날없음11-21(토) 오전']);
    expect(qa('[data-erp-aside] ol li').map((n) => n.textContent))
      .toEqual(['1FOMS 시공일 · 시간대 쓰기 — 주문 화면 시공일 칸과 같은 기능', '2손님 알림톡 1건 — 시공일 안내']);
    expect(q('[data-erp-aside] .f-progress span').style.width).toBe('88%');
    expect(q('[data-erp-form]').hidden).toBe(true);
    expect(q('[data-erp-card="11"]').classList.contains('is-selected')).toBe(true);
    expect(buttons()).toEqual(['', '승인', '수정 후 승인', '보류', '날짜가 틀림', '손님 말을 잘못 읽음', '팀 자리 없음', '이미 처리함', '그 밖']);
    await s.click('[data-erp-aside] [data-erp-act="approve"]');
    expect(text('[data-erp-aside] [data-erp-card-status]')).toBe('제안 후에 주문 내용이 바뀌었습니다. 다시 확인해 주세요.');
    expect(text('[data-erp-aside] h2')).toBe('할 일 11 — #11 11-20(금) 오후 → 11-21(토) 오전');
    await s.click('[data-erp-aside] [data-erp-act="approve"]');
    expect(posts(s).map((p) => (p[1] as { base_version: number }).base_version)).toEqual([3, 4]);
    expect(posts(s)[0]![1]).not.toHaveProperty('edits');
    expect([q('[data-ds-inbox-aside]').hidden, text('[data-erp-status]')]).toEqual([true, '시공일을 잡았어요.']);
    expect(s.calls.filter((c) => c[1] === `${API}/inbox`)).toHaveLength(3);
  });

  it('사람을 골라야 승인할 수 있다', async () => {
    const pick = detail({ ...CARDS[2], mode: 'run' }, { base_version: 7, params: [{ name: 'user_ids', label: '도면 담당', kind: 'users',
      value: [], choices: [{ value: 5, label: '홍길동' }, { value: 6, label: '김철수' }] }] });
    const s = await open({ routes: { ...inboxRoute(), ...propose(13, ok(pick)), ...decision(13, 'approve', executed('맡겼어요.')) } });
    await openCard(s, 13);
    const gate = () => [qa('[data-erp-aside] [data-erp-act="approve"], [data-erp-aside] [data-erp-act="approve-edit"]')
      .map((b) => (b as HTMLButtonElement).disabled), text('[data-erp-missing]')];
    expect(q('[data-erp-form]').hidden).toBe(false);
    expect(gate()).toEqual([[true, true], '다음 값을 입력해야 승인할 수 있습니다: 도면 담당']);
    q<HTMLInputElement>('[data-erp-param="user_ids"] input[value="5"]').checked = true;
    await s.fire('[data-erp-param="user_ids"] input[value="5"]', 'change');
    expect(gate()).toEqual([[false, false], '']);
    await s.click('[data-erp-act="approve-edit"]');
    expect(posts(s)[0]![1]).toEqual({ base_version: 7, view_ms: 0, edits: { user_ids: [5] } });
  });

  it('거절 칩, 카드 승인은 자세히를 먼저 읽는다', async () => {
    const steps = ['FOMS AS 접수 — AS 접수 창과 같은 기능', "AS 기록에 접수 내용 · '접수됨' 줄"];
    const s = await open({ routes: { ...inboxRoute(), ...propose(12, ok(detail(CARDS[1]!, { params: [], steps }))),
      ...decision(12, 'approve', executed('AS 를 접수했어요.')), ...decision(11, 'reject', ok({ status: 'rejected' })) } });
    const box = () => q('[data-erp-card="11"] [data-erp-reject-box]').hidden;
    expect(box()).toBe(true);
    await s.click('[data-erp-card="11"] [data-erp-act="reject-open"]');
    expect(box()).toBe(false);
    await s.click('[data-erp-card="11"] [data-erp-code="misread"]');
    expect(text('[data-erp-status]')).toBe('거절했습니다. 같은 제안은 다시 올라오지 않습니다.');
    expect(posts(s)[0]![1]).toEqual({ code: 'misread', view_ms: null });
    await s.click('[data-erp-card="12"] [data-erp-act="approve"]');
    expect(s.calls.slice(-3).map((c) => `${c[0]} ${c[1]}`)).toEqual([`GET ${API}/proposals/12`,
      `POST ${API}/proposals/12/approve`, `GET ${API}/inbox`]);
    expect(posts(s)[1]![1]).toEqual({ base_version: 3, view_ms: null });
    expect(text('[data-erp-status]')).toBe('AS 를 접수했어요.');
  });
});

describe('폰 · 손님 알림톡 · 주소', () => {
  it('폰 카드는 폰 목록 맨 앞, 폰에서 되는 것만 승인', async () => {
    const s = await open({ phone: true, routes: { ...inboxRoute(), ...propose(13, ok(detail(CARDS[2]!, { params: [] }))) } });
    const list = q('[data-ds-phone-list]');
    expect(Array.from(list.children).map((n) => [n.getAttribute('data-erp-card'), !!n.querySelector('[data-erp-act="approve"]')]))
      .toEqual([['11', true], ['12', true], ['14', true], [null, false]]);
    expect(list.children[0]!.textContent).toBe('AI 업무 제안일정 AI01-01할 일 11 — #11 없음 → 11-21(토) 오전없음에서11-21(토) 오전상담 · 토요일 원함승인');
    const held = q('[data-ds-phone-pc-list]').children[0] as HTMLElement;
    held.querySelector<HTMLElement>('[data-erp-act="open"]')!.click();
    await s.setPhone(true);
    expect(held.textContent!.endsWith('PC에서 승인')).toBe(true);
    expect(q('[data-ds-inbox-aside]').hidden).toBe(false);
    expect(buttons()).not.toContain('승인');
    expect(buttons()).toContain('보류');
    expect(qa('[data-erp-aside] .f-help').map((n) => n.textContent)).toContain('이 제안은 PC에서 승인해 주세요.');
  });

  it.each([false, true])('손님 알림톡이 같이 나가면 바로 보내지 않고 옆 창을 연다 (폰 %s)', async (phone) => {
    const s = await open({ phone, routes: { ...detailRoute(), ...approval(11) } });
    await s.click(`${phone ? '[data-ds-phone-list]' : '[data-erp-cards]'} [data-erp-card="11"] [data-erp-act="approve"]`);
    expect(posts(s)).toEqual([]);
    expect(q('[data-ds-inbox-aside]').hidden).toBe(false);
    expect(text('[data-erp-aside] [data-erp-card-status]')).toBe(NOTICE_FIRST);
    expect(qa('[data-erp-aside] ol li').map((n) => n.textContent)).toContain('2손님 알림톡 1건 — 시공일 안내');
    expect(q('[data-erp-aside] [data-erp-form]').hidden).toBe(true);
  });

  it('알림톡 줄을 본 뒤 옆 창의 승인은 한 번만 보낸다', async () => {
    const s = await open({ routes: { ...detailRoute(), ...approval(11) } });
    await s.click('[data-erp-cards] [data-erp-card="11"] [data-erp-act="approve"]');
    await s.click('[data-erp-aside] [data-erp-act="approve"]');
    expect(posts(s)).toEqual([[`${API}/proposals/11/approve`, { base_version: 3, view_ms: 0 }]]);
  });

  it.each([
    { steps: ['FOMS 시공일 · 시간대 쓰기 — 주문 화면 시공일 칸과 같은 기능'] },
    { field: '손님 알림톡(시공일 안내)', params: [], steps: ['손님 알림톡 1건 — 시공일 안내(시공일 · 시간대만)'] },
  ])('카드에 안 보이는 알림톡이 없으면 한 번에 승인 (%#)', async (extra) => {
    const s = await open({ routes: { ...detailRoute(extra), ...approval(11) } });
    await s.click('[data-erp-cards] [data-erp-card="11"] [data-erp-act="approve"]');
    expect(posts(s)).toEqual([[`${API}/proposals/11/approve`, { base_version: 3, view_ms: null }]]);
    expect(q('[data-ds-inbox-aside]').hidden).toBe(true);
  });

  it('같은 곳 주소만 링크가 된다', async () => {
    const bad = ['//evil.example/x', '/\\evil.example', 'javascript:alert(1)', 'https://evil.example', null];
    const chips = [...bad.map((href, i) => ({ kind: 'order', label: `근거 ${i}`, href })),
      { kind: 'order', label: '근거 좋음', href: '/erp/orders/21' }];
    const cards = [card(21, 'schedule', { evidence: chips }), card(22, 'ops', { mode: 'link', order_href: '//evil.example/o' })];
    await open({ routes: inboxRoute({ ...INBOX, cards, counts: { total: 2, by_agent: {}, snoozed: 0 } }) });
    expect(qa('[data-erp-cards] [data-erp-card="21"] .f-chip').map((n) => [n.tagName, n.getAttribute('href'), n.textContent]))
      .toEqual([...bad.map((_h, i) => ['SPAN', null, `근거 ${i}`]), ['A', '/erp/orders/21', '근거 좋음']]);
    const go = q('[data-erp-card="22"] .f-btn-primary');
    expect([go.tagName, go.getAttribute('href'), go.textContent]).toEqual(['SPAN', null, '주문에서 처리']);
  });
});

describe('처리된 제안 · 나중에 · 다른 보기', () => {
  it('이미 처리된 제안은 결과만 — 결정 단추 · 거절 칩 · 경고 없음', async () => {
    const s = await open({ routes: detailRoute({ status: 'rejected', base_changed: true,
      done: { status: 'rejected', label: '거절했어요 — 날짜가 틀림', by: '이영희', at: '2030-01-02 10:00' } }) });
    await openCard(s, 11);
    const look = text('[data-erp-aside]');
    expect(q('[data-erp-done="rejected"]')).toBeTruthy();
    expect(look).toContain('이미 처리된 제안입니다거절했어요 — 날짜가 틀림, 이영희, 2030-01-02 10:00');
    expect(buttons()).toEqual(['']);
    for (const word of ['주문 내용이 바뀌었습니다', '거절 사유를 하나', '승인하면 처리되는 순서']) expect(look).not.toContain(word);
  });

  it('결정 단추는 한 줄, 승인율은 2주', async () => {
    const s = await open({ routes: detailRoute() });
    await openCard(s, 11);
    expect(Array.from(q('[data-erp-aside] .fb-erp-decide').children).map((n) => n.textContent)).toEqual(['승인', '수정 후 승인', '보류']);
    expect(text('[data-erp-aside]')).toContain('2주 승인율');
    expect(text('[data-erp-aside]')).not.toContain('14일');
  });

  it('볼 수 없는 제안 주소는 빨갛지 않은 쉬운 글', async () => {
    await open({ search: '?tab=inbox&proposal=99' });
    expect(text('[data-erp-status]')).toBe('이 제안을 열 수 없습니다. 이미 처리됐거나 내가 맡은 업무가 아닙니다.');
    expect(q('[data-erp-status]').classList.contains('is-error')).toBe(false);
    expect(q('[data-ds-inbox-aside]').hidden).toBe(true);
  });

  it("접은 제안은 '나중에 볼 것' 수를 알리고, 그 묶음을 열면 그것만 보인다", async () => {
    const s = await open();
    expect(s.counts).toContainEqual(['snoozed', 1]);
    s.root.setAttribute('data-ds-inbox-bin', 'later');
    document.dispatchEvent(new CustomEvent('ds:inbox-bin'));
    expect([ids('[data-erp-cards]'), text('[data-erp-count]')]).toEqual([['15'], '1']);
  });

  it.each(['recheck', 'releases'])('%s 보기의 왼쪽 AI 직원 수도 같다', async (view) => {
    const s = await open({ view });
    expect(['cs', 'schedule', 'ops'].map((k) => text(`[data-erp-agent-count="${k}"]`))).toEqual(['2', '1', '1']);
    expect(qa('[data-erp-agent-nav]').map((n) => n.classList.contains('fb-nav-item--muted'))).toEqual([false, false, false]);
    expect(s.counts).toEqual([['actions', 4], ['snoozed', 1]]);
    expect(s.calls).toEqual([['GET', `${API}/inbox`]]);
  });
});
