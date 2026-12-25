/** 승인 대기 'AI 업무 제안' — 통째로 켜서, 켠 뒤와 누른 뒤마다 옛 화면과 HTML · 보낸 요청을 견준다. */
import { afterEach, describe, expect, it } from 'vitest';
import { API, CARDS, card, close, decision, detail, flush, INBOX, inboxRoute, no, ok, open, propose, q, type Options,
  type Screen } from './inbox-erp-screen';

type Step = (screen: Screen) => Promise<unknown>;

const click = (sel: string): Step => (s) => s.click(sel);
const act = (n: number, name: string): Step => click(`[data-erp-cards] [data-erp-card="${n}"] [data-erp-act="${name}"]`);
const aside = (name: string): Step => click(`[data-erp-aside] [data-erp-act="${name}"]`);
const set = (sel: string, props: object, type = 'change'): Step => async (s) => {
  Object.assign(q(sel), props);
  await s.fire(sel, type);
};
const bin = (name: string): Step => async (s) => {
  s.root.setAttribute('data-ds-inbox-bin', name);
  document.dispatchEvent(new CustomEvent('ds:inbox-bin'));
  await flush();
};
const escape: Step = async () => {
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  await flush();
};

async function trace(options: Options, steps: Step[]) {
  const screen = await open(options);
  const seen = [screen.snap()];
  for (const step of steps) {
    await step(screen);
    seen.push(screen.snap());
  }
  close();
  return seen;
}

async function same(options: Options, steps: Step[] = []): Promise<void> {
  const old = await trace({ ...options, side: 'old' }, steps);
  const now = await trace({ ...options, side: 'new' }, steps);
  expect(old[old.length - 1]!.calls.length).toBeGreaterThan(0);
  now.forEach((seen, i) => expect(seen, `${i}번째`).toEqual(old[i]));
}

const done = ok({ status: 'executed', message: '시공일을 잡았어요.' });
const plain = ok({ status: 'executed' });
const quiet = { steps: ['FOMS AS 접수'], params: [] };
const people = detail(card(13, 'ops'), { base_version: 7, params: [{ name: 'user_ids', label: '도면 담당', kind: 'users', value: [],
  choices: [{ value: 5, label: '홍길동' }, { value: 6, label: '김철수' }] }] });
const asked = detail(CARDS[0]!, { change_reason: { required: true, codes: [{ value: 'customer', label: '손님 요청' }] },
  params: [{ name: 'place', label: '장소', kind: 'choice', value: 'a', choices: [{ value: 'a', label: '가' }, { value: 'b', label: '나' }] },
    { name: 'memo', label: '메모', kind: 'masked_text', value: null }, { name: 'who', label: '사람', kind: 'users', value: [], choices: [] },
    { name: 'note', label: '덧말', kind: 'flag', value: false, required: true }] });
const odd = [card(21, 'schedule', { status: 'failed', base_changed: true, evidence: [{ kind: 'x', label: '밖', href: '//a.test' }] }),
  card(22, 'cs', { mode: 'link', order_href: '/\\a.test', evidence: [], created_at: null }),
  card(23, 'cs', { mode: 'people', agent_label: undefined, snoozed: true }),
  card(24, 'etc', { agent_label: '기타', phone_ok: false }), card(25, 'ops')];

afterEach(close);

describe('목록', () => {
  it('셋까지 · 더 보기 · 직원 거르기 · 나중에 볼 것 · 전체로 돌아가기', () => same({}, [click('[data-erp-act="more"]'),
    click('[data-erp-agent-nav="cs"]'), click('[data-erp-agent-nav="cs"]'), click('[data-erp-agent-nav="ops"]'),
    click('[data-ds-nav="inbox"]'), bin('later'), bin('')]));

  it('폰 모습 · 화면 폭이 바뀔 때', () => same({ phone: true }, [click('[data-erp-agent-nav="cs"]'), (s) => s.setPhone(false),
    click('[data-erp-agent-nav="cs"]'), (s) => s.setPhone(true)]));

  it('드문 카드 · 주소의 직원 · 빈 목록', async () => {
    const data = { cards: odd, counts: {}, reject_codes: [] };
    await same({ routes: inboxRoute(data) }, [click('[data-erp-act="more"]'), bin('later')]);
    await same({ routes: inboxRoute(data), search: '?tab=inbox&agent=cs', phone: true });
    await same({ routes: inboxRoute({ cards: [] }) }, [bin('later')]);
  });

  it('읽기가 실패하면 알림', async () => {
    const routes = { [`GET ${API}/inbox`]: [no(500, '읽지 못했습니다.')] };
    await same({ routes });
    await same({ routes, phone: true });
  });

  it('바탕이 준비를 알리기 전에는 읽지 않는다', () => same({ ready: false }, [async (s) => {
    s.root.dispatchEvent(new CustomEvent('ds:inbox-ready'));
    document.dispatchEvent(new Event('DOMContentLoaded'));
    await flush();
  }]));
});

describe('옆 창', () => {
  const routes = { ...inboxRoute(), ...propose(11, ok(detail(CARDS[0]!))), ...decision(11, 'approve',
    no(409, '주문이 바뀌었어요.', { code: 'ACTION_BASE_CHANGED', card: detail(CARDS[0]!, { base_version: 4, base_changed: true }) }),
    no(200, '실패', { reason: '그날은 자리가 없습니다.' }), no(403, '권한이 없습니다.'), done) };

  it('열기 · 바뀐 주문 · 실패 · 승인', () => same({ routes }, [act(11, 'open'), aside('approve'), aside('approve'),
    aside('approve'), aside('approve')]));

  it('닫기 · Esc · 고쳐서 승인', () => same({ routes: { ...routes, ...decision(11, 'approve', plain) } }, [act(11, 'open'),
    aside('close'), act(11, 'open'), escape, act(11, 'open'), aside('edit'), set('[data-erp-param="date"]', { value: '' }, 'input'),
    set('[data-erp-param="date"]', { value: '2030-12-01' }), set('[data-erp-param="time"]', { value: '' }),
    set('[data-erp-param="notify_customer"]', { checked: false }), aside('approve-edit')]));

  it('사람을 골라야 승인', () => same({ routes: { ...inboxRoute({ ...INBOX, cards: [card(13, 'ops')] }), ...propose(13, ok(people)),
    ...decision(13, 'approve', done) } }, [act(13, 'open'), set('[data-erp-param="user_ids"] input[value="5"]', { checked: true }),
    aside('approve-edit')]));

  it('변경 사유 · 고르기 · 글 칸 · 켜고 끄기', () => same({ routes: { ...inboxRoute(), ...propose(11, ok(asked)),
    ...decision(11, 'approve', done) } }, [act(11, 'approve'), set('[data-erp-param="place"]', { value: 'b' }),
    set('[data-erp-param="memo"]', { value: ' 메모 ' }, 'input'), set('[data-erp-param="note"]', { checked: true }),
    set('[data-erp-reason="code"]', { value: 'customer' }), set('[data-erp-reason="note"]', { value: ' 전화 ' }, 'input'),
    aside('approve')]));

  it('이미 처리된 제안 · 접은 제안 · 폰에서 못 하는 제안', async () => {
    const closed = detail(CARDS[0]!, { snoozed: true, base_changed: true, steps: [], evidence: [], reason: '', rate: {},
      done: { status: 'rejected', label: '거절했어요', by: '홍길동', at: '2030-01-02 10:00' } });
    await same({ routes: { ...inboxRoute(), ...propose(11, ok(closed)) } }, [act(11, 'open')]);
    const list = '[data-ds-phone-pc-list] [data-erp-card="13"] [data-erp-act="open"]';
    await same({ phone: true, routes: { ...inboxRoute(), ...propose(13, ok(detail(CARDS[2]!, { snoozed: true,
      rate: { days: 10, pct: null }, done: undefined }))) } }, [click(list)]);
  });

  it('주소로 열기 — 있는 것 · 볼 수 없는 것', async () => {
    await same({ search: '?tab=inbox&proposal=11', routes: { ...inboxRoute(), ...propose(11, ok(detail(CARDS[0]!))) } });
    await same({ search: '?tab=inbox&proposal=99' });
    await same({ search: '?proposal=11', routes: { ...inboxRoute(), ...propose(11, no(500, '서버 오류')) } });
  });
});

describe('카드에서 결정', () => {
  const routes = { ...inboxRoute(), ...propose(11, ok(detail(CARDS[0]!))), ...propose(12, ok(detail(CARDS[1]!, quiet))),
    ...propose(14, no(500, '읽지 못했습니다.')), ...decision(12, 'approve', done),
    ...decision(11, 'reject', no(409, '이미 처리됐습니다.'), ok({})), ...decision(11, 'snooze', no(400, '안 됩니다.'), ok({})) };

  it('거절 칩 · 바로 승인 · 알림톡이 있으면 옆 창 · 보류', () => same({ routes }, [act(11, 'reject-open'), act(11, 'reject-open'),
    act(11, 'reject-open'), click('[data-erp-card="11"] [data-erp-code="misread"]'), act(12, 'approve'),
    act(11, 'approve'), aside('snooze'), aside('snooze')]));

  it('옆 창의 거절 · 읽기 실패 · 폰 승인', async () => {
    await same({ routes }, [act(11, 'open'), click('[data-erp-aside] [data-erp-code="other"]'),
      click('[data-erp-aside] [data-erp-code="other"]'), click('[data-erp-act="more"]'), act(14, 'approve')]);
    await same({ routes, phone: true }, [click('[data-ds-phone-list] [data-erp-card="12"] [data-erp-act="approve"]'),
      click('[data-ds-phone-list] [data-erp-card="11"] [data-erp-act="approve"]')]);
  });
});

describe('다른 보기의 왼쪽 수', () => {
  it('수만 채운다 · 실패하면 그대로', async () => {
    await same({ view: 'recheck' });
    await same({ view: 'releases', routes: inboxRoute({}) }, []);
    await same({ view: 'recheck', ready: false }, [async (s) => {
      s.root.dispatchEvent(new CustomEvent('ds:inbox-ready'));
      await flush();
    }]);
    await same({ view: 'recheck', routes: { [`GET ${API}/inbox`]: [no(500, '읽지 못했습니다.')] } });
  });
});
