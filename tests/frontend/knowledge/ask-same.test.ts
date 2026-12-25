/** 나누어 다시 쓴 물어보기 화면이 옛 화면과 같은 모양을 그리고 같은 요청을 보내는지 눌러 가며 견준다. 옛 코드를 지울 때 함께 지운다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { oldFunctions } from './old-screen';

const OLD = ['brain-view.js', 'brain-dom.js', 'brain-ask-view.js', 'ds/ds-ask-view.js', 'ds/ds-ask-turn.js',
  'ds/ds-ask-past.js', 'ds/ds-ask.js'];

const PAGE = `
<div data-ds-ask data-display='{"confidences":{"confirmed":"확정"}}' data-state-url="/c/state" data-ask-url="/c/ask"
  data-history-url="/c/history" data-feedback-url="/c/questions/0/feedback" data-question-url="/c/questions/0"
  data-team-url="/c/questions/0/ask-team" data-item-base="/brain/items/" data-me="합성">
  <span data-ds-ask-left></span><p data-ds-ask-state></p><section data-ds-ask-log></section>
  <form data-ds-ask-form><textarea data-ds-ask-input></textarea><button type="submit" data-ds-ask-submit></button>
    <p data-ds-ask-status></p></form>
</div>
<nav data-ds-ask-side><button type="button" data-ds-ask-new></button><span data-ds-ask-today-count></span>
  <div data-ds-ask-today></div><div data-ds-ask-week></div><p data-ds-ask-history-status></p></nav>
<aside data-ds-ask-aside><div data-ds-ask-read>주문 번호를 넣으면 여기에 표시됩니다.</div></aside>`;

const EVIDENCE = [
  { key: 'common/one', name: '첫 지식', type: 'spec', confidence: 'confirmed', checked_at: '2026-10-30', followed: false },
  { key: 'common/two', name: '이어진 지식', type: 'spec', confidence: null, checked_at: null, followed: true }];

const ERP = {
  id: 1, answer: '합성 주문 답', unknown: false, kind: 'erp', certainty: 'medium', confidence: 'confirmed', evidence: EVIDENCE,
  checks: [{ key: 'common/old', name: '옛 조건', why: '' }], card_links: true, left_today: 4, question: '#1 언제?',
  masked: [{ label: '전화', n: 1 }], masked_count: 1,
  erp: { order: { id: 1, stage: 's', stage_label: '시공', stage_tone: 'success', products: ['붙박이장'], manager_label: '담당',
    masked: ['손님 이름'] }, visits: [{ kind: 'construction', label: '시공', day: '2026-11-20', time_label: '오전', state: '잡힘' }],
  tools: [{ name: 'read', label: '읽기', what: '주문', ms: 1349 }], change_asked: true },
};

const UNKNOWN = { id: 2, answer: '모릅니다', unknown: true, team: 'drawing', team_label: '도면팀', team_sent: false, gap: true,
  found: 3, evidence: [], checks: [], card_links: false, left_today: 3, question: '몰딩 높이?', masked: [], masked_count: 0 };

const PAST = { ...UNKNOWN, id: 9, question: '지난 질문', mine: false, asked_at: '2026-11-12T16:00', team_sent: true };

const HISTORY = { today: [{ id: 9, text: '지난 질문', unknown: true, ask_label: '도면팀', asked_at: '2026-11-14T10:42' }],
  week: [{ id: 8, text: '출장비?', erp: true, certainty_label: '보통', asked_at: '2026-11-12T16:00' }] };

type Sent = [string, string, string];

function server(sent: Sent[], asked: number[], broken: RegExp | null) {
  return async (url: string, init?: RequestInit): Promise<Response> => {
    const method = init?.method || 'GET';
    sent.push([method, url, String(init?.body || '')]);
    const failed = (error: string): Response => new Response(JSON.stringify({ success: false, error }), { status: 500 });
    if (broken?.test(url)) return failed('잠시 안 됩니다');
    let data: unknown = {};
    if (url === '/c/state') data = { enabled: true, can_ask: true, left_today: 5 };
    else if (url === '/c/history') data = HISTORY;
    else if (url === '/c/ask') data = asked.shift() === 0 ? ERP : UNKNOWN;
    else if (url.endsWith('/feedback')) data = { raised: [] };
    else if (url.endsWith('/ask-team')) data = { already: false, team_label: '도면팀', sent: 2 };
    else if (url === '/c/questions/9') data = PAST;
    else return new Response(JSON.stringify({ success: false, error: '없는 질문' }), { status: 404 });
    return new Response(JSON.stringify({ success: true, data }), { status: 200 });
  };
}

const settle = (): Promise<unknown> => new Promise((done) => setTimeout(done, 5));

async function press(selector: string): Promise<void> {
  document.querySelector<HTMLElement>(selector)!.click();
  await settle();
}

async function type(text: string): Promise<void> {
  document.querySelector<HTMLTextAreaElement>('[data-ds-ask-input]')!.value = text;
  document.querySelector<HTMLFormElement>('[data-ds-ask-form]')!.dispatchEvent(new Event('submit', { cancelable: true }));
  await settle();
}

/** 화면에서 할 수 있는 일을 차례로 한다. */
const STEPS: (() => Promise<unknown>)[] = [
  () => settle(),
  () => type('  '),
  () => type('#1 언제?'),
  () => type('몰딩 높이?'),
  () => press('[data-question="1"] [data-feedback="helpful"]'),
  () => press('[data-question="1"] [data-feedback="wrong"]'),
  async () => {
    document.querySelector<HTMLTextAreaElement>('[data-question="1"] [data-fix-note]')!.value = ' 600 ';
    await press('[data-question="1"] [data-fix-send]');
  },
  () => press('[data-question="2"] [data-ds-ask-team-send]'),
  () => press('[data-question="1"]'),
  () => press('[data-ds-ask-new]'),
  () => press('[data-ds-ask-pick="9"]'),
  () => press('[data-ds-ask-pick="9"]'),
  () => press('[data-ds-ask-pick="8"]'),
];

async function play(load: () => Promise<unknown>, broken: RegExp | null): Promise<{ screens: string[]; sent: Sent[] }> {
  const sent: Sent[] = [];
  const screens: string[] = [];
  document.body.innerHTML = PAGE;
  vi.stubGlobal('fetch', server(sent, [0, 1], broken));
  await load();
  for (const step of STEPS) {
    // 요청이 막힌 판에서는 답 카드가 없어 누를 곳이 없는 걸음이 있다
    await step().catch(() => settle());
    const values = Array.from(document.querySelectorAll('textarea'), (t) => t.value);
    const off = Array.from(document.querySelectorAll('button'), (b) => b.disabled);
    screens.push(document.body.innerHTML + JSON.stringify([values, off]));
  }
  return { screens, sent };
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date(2026, 10, 14, 10, 42));
  vi.spyOn(window.performance, 'now').mockReturnValue(0);
  vi.resetModules();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** 옛 화면과 새 화면을 같은 걸음으로 눌러 보고 돌려준다. */
async function both(broken: RegExp | null = null) {
  const before = await play(async () => {
    delete (window as unknown as Record<string, unknown>).__FOMS_DS_ASK_BOUND;
    oldFunctions('FOMS_DS_ASK_PAST', ...OLD);
  }, broken);
  const after = await play(() => import('../../../frontend/knowledge/ask/main'), broken);
  expect(after.sent).toEqual(before.sent);
  after.screens.forEach((screen, i) => expect(screen, `${i}번째`).toBe(before.screens[i]));
  return before;
}

describe('물어보기 화면', () => {
  it('누를 때마다 옛 화면과 같은 모양이고 같은 요청을 보낸다', async () => {
    const seen = await both();
    expect(seen.sent.map((s) => s[1])).toContain('/c/questions/2/ask-team');
    expect(seen.screens[STEPS.length - 1]).toContain('없는 질문');
    expect(seen.screens[STEPS.length - 1]).toContain('(연결로 찾음)');
  });

  it('요청이 막혀도, 주소에 질문 번호가 있어도 옛 화면과 같다', async () => {
    window.history.replaceState(null, '', '?question=9');
    const posts = await both(/feedback|ask-team|state|history/);
    expect(posts.sent.map((s) => s[1])).toContain('/c/questions/9');
    expect(posts.screens[STEPS.length - 1]).toContain('잠시 안 됩니다');
    vi.resetModules();
    await both(/ask$|questions/);
    window.history.replaceState(null, '', '/');
  });
});
