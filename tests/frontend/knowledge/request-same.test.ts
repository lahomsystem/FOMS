/** 문장으로 고치기 · 관리 칸을 옮긴 화면이 옛 화면과 같은 모양을 그리고 같은 요청을 보내는지 눌러 가며 견준다. 옛 코드를 지울 때 함께 지운다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { oldFunctions } from './old-screen';

const BASE = ['brain-view.js', 'brain-dom.js'];

type Answer = { status?: number; data?: unknown; error?: string };
type Server = (method: string, url: string, body: string) => Answer;
type Step = () => unknown;

const settle = (): Promise<unknown> => new Promise((done) => setTimeout(done, 5));
const find = <T extends Element = HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;
const click = (selector: string): Step => () => find(selector).click();
const fill = (selector: string, value: string): Step => () => {
  const node = find<HTMLInputElement>(selector);
  node.value = value;
  node.dispatchEvent(new Event('input', { bubbles: true }));
};
const submit = (selector: string): Step => () => find(selector).dispatchEvent(new Event('submit', { cancelable: true }));

let moved: string[] = [];

/** 지금 화면 — 모양, 칸의 값 · 잠김 · 체크, 초점, 화면 옮기기 · 다시 읽기. */
function snapshot(): string {
  const controls = Array.from(document.querySelectorAll<HTMLInputElement>('input, textarea, button, select'),
    (n) => [n.value, n.disabled, n.checked]);
  return document.body.innerHTML + JSON.stringify([controls, document.activeElement?.outerHTML, moved]);
}

async function play(page: string, server: Server, load: () => unknown, steps: Step[]) {
  const sent: string[] = [];
  const screens: string[] = [];
  moved = [];
  document.body.innerHTML = page;
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const method = init?.method || 'GET';
    sent.push(`${method} ${url} ${String(init?.body || '')}`);
    const got = server(method, url, String(init?.body || ''));
    return new Response(JSON.stringify({ success: !got.error, data: got.data, error: got.error }), { status: got.status || 200 });
  });
  await load();
  for (const step of [() => undefined, ...steps]) {
    await step();
    screens.push(snapshot());
    await settle();
    screens.push(snapshot());
  }
  return { screens, sent };
}

interface Case { page: string; server: () => Server; old: string[]; load: () => Promise<unknown>; steps: Step[] }

async function same(c: Case) {
  const before = await play(c.page, c.server(), () => oldFunctions('FOMS_BRAIN_DOM', ...BASE, ...c.old), c.steps);
  const after = await play(c.page, c.server(), c.load, c.steps);
  expect(after.sent).toEqual(before.sent);
  expect(after.screens.length).toBe(before.screens.length);
  after.screens.forEach((screen, i) => expect(screen, `${i}번째`).toBe(before.screens[i]));
  return before;
}

beforeEach(() => {
  for (const key of ['ASK_ADMIN', 'REQS', 'REQ_START', 'REQ']) {
    delete (window as unknown as Record<string, unknown>)[`__FOMS_DS_${key}_BOUND`];
  }
  vi.spyOn(window.location, 'assign').mockImplementation((url) => void moved.push(String(url)));
  vi.spyOn(window.location, 'reload').mockImplementation(() => void moved.push('reload'));
  vi.resetModules();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const BUNDLE = `
<div data-ds-req data-ds-req-status-code="preview" data-apply-url="/r/apply" data-discard-url="/r/discard"
  data-revert-url="/r/revert" data-answer-url="/r/answer">
  <ol><li data-ds-req-line="2"><button type="button" data-ds-req-skip="2" aria-pressed="false"><span data-ds-req-skip-text>제외</span></button>
    <p data-ds-req-skipped hidden>이 항목은 빼고 반영합니다</p></li>
  <li data-ds-req-line="1"><button type="button" data-ds-req-skip="1" aria-pressed="false"><span data-ds-req-skip-text>제외</span></button></li></ol>
  <form data-ds-req-answer-form><input data-ds-req-answer><button type="submit" data-ds-req-answer-send>답하기</button></form>
  <button type="button" data-ds-req-apply>이대로 반영</button><button type="button" disabled data-off>잠긴 단추</button>
  <span data-ds-req-confirm="discard"><button type="button" data-ds-req-ask>버리기</button><span data-ds-req-sure hidden>
    <button type="button" data-ds-req-do="discard">네</button><button type="button" data-ds-req-no>취소</button></span></span>
  <p data-ds-req-act-status></p>
</div>`;

const bundleServer = (): Server => {
  let calls = 0;
  return () => (++calls < 3 ? { error: '지금은 안 됩니다', status: 409 } : { data: {} });
};

const START = `
<form data-ds-req-form data-start-url="/r" data-request-base="/brain/requests/"><input data-ds-req-text>
  <button type="submit" data-ds-req-submit>분석</button><p data-ds-req-status></p></form>
<form data-ds-ask-form><textarea data-ds-ask-input></textarea><button type="submit" data-ds-ask-submit>묻기</button>
  <button type="button" data-ds-ask-change data-start-url="/r" data-request-base="/brain/requests/">넣기</button>
  <p data-ds-ask-status></p></form>`;

const startServer = (): Server => {
  const answers: Answer[] = [{ error: '가려야 할 글이 있습니다' }, { data: {} }, { data: { id: 7 } }, { data: { id: 8 } }];
  return () => answers.shift() || { data: { id: 9 } };
};

const LIST = `
<div data-ds-inbox><p data-ds-reqs-status></p>
  <ol data-ds-reqs data-list-url="/r" data-request-base="/brain/requests/" data-tones='{"ready":["success",false]}'></ol>
  <button type="button" data-ds-reqs-prev disabled>이전</button><span data-ds-reqs-text></span>
  <button type="button" data-ds-reqs-next disabled>다음</button></div>`;

const ROWS = [
  { id: 1, status: 'ready', status_label: '반영함', summary: '요약', text: '글', created_at: '2026-11-18T01:05:00', applied: 2, pending: 1 },
  { id: 2, status: 'zzz', status_label: '분석 중', summary: '', text: '원래 글', created_at: null, lines: 3 }];

const listServer = (): Server => (_m, url) => {
  if (url.endsWith('page=3')) return { error: '읽지 못했습니다', status: 500 };
  const page = Number(url.split('=')[1]);
  return { data: { items: ROWS, page, pages: 3, total: 41 } };
};

const ADMIN = `
<div data-ds-ask data-display='{"layers":{"common":"공통"}}' data-settings-url="/c/settings"></div>
<nav data-ds-ask-side><a data-ds-ask-admin-link="settings">설정</a><span data-ds-ask-gap-count hidden></span>
  <span data-ds-ask-wrong-count hidden></span></nav>
<details data-ds-ask-admin><form data-ds-ask-settings><div data-ds-ask-fields></div><button type="submit">저장</button>
  <p data-ds-ask-settings-status></p></form></details>
<div data-ds-ask-gaps-box><p data-ds-ask-gaps-status></p><ul data-ds-ask-gaps></ul></div>`;

const FIELDS = [
  { name: 'on', label: '스위치', kind: 'bool', value: false, help: '켜고 끕니다' },
  { name: 'model', label: '모델', kind: 'choice', value: 'a', choices: [{ value: 'a', label: '가' }, { value: 'b', label: '나' }] },
  { name: 'tokens', label: '최대 출력', kind: 'int', value: 100, low: 1, high: 500, unit: '개' },
  { name: 'cap', label: '하루 돈 상한', kind: 'money', value: null }];

const tell = (detail: unknown): Step => () => find('[data-ds-ask]').dispatchEvent(new CustomEvent('ds:ask-state', { detail }));

const adminServer = (): Server => {
  const answers: Answer[] = [{ error: '그 사이에 바뀌었습니다', status: 409 },
    { data: { settings: { version: 2, fields: FIELDS }, cap_ready: false } },
    { data: { settings: { version: 3, fields: FIELDS }, cap_ready: true } }];
  return () => answers.shift() || { error: '저장하지 못했습니다', status: 500 };
};

describe('문장으로 고치기 · 관리 칸', () => {
  it('묶음 화면을 누를 때마다 옛 화면과 같다', async () => {
    const seen = await same({ page: BUNDLE, server: bundleServer, old: ['ds/ds-request.js'],
      load: () => import('../../../frontend/knowledge/request/main'),
      steps: [click('[data-ds-req-skip="2"]'), click('[data-ds-req-skip="1"]'), click('[data-ds-req-skip="1"]'),
        click('[data-ds-req-ask]'), click('[data-ds-req-no]'), click('[data-ds-req-ask]'), click('[data-ds-req-do]'),
        fill('[data-ds-req-answer]', '  '), submit('[data-ds-req-answer-form]'), fill('[data-ds-req-answer]', ' 600 '),
        submit('[data-ds-req-answer-form]'), click('[data-ds-req-apply]')] });
    expect(seen.sent).toEqual(['POST /r/discard {}', 'POST /r/answer {"text":"600"}', 'POST /r/apply {"skip":[2]}']);
    expect(seen.screens.join('')).toContain('reload');
  });

  it('분석 중인 묶음은 5초 뒤에 옛 화면처럼 다시 읽는다', async () => {
    const page = BUNDLE.replace('"preview"', '"analyzing"');
    const waits: unknown[] = [];
    const real = window.setTimeout.bind(window);
    vi.spyOn(window, 'setTimeout').mockImplementation(((run: () => void, ms?: number) => {
      if (ms === 5000) { waits.push(ms); run(); return 0; }
      return real(run, ms);
    }) as typeof window.setTimeout);
    await same({ page, server: bundleServer, old: ['ds/ds-request.js'],
      load: () => import('../../../frontend/knowledge/request/main'), steps: [] });
    expect(waits).toEqual([5000, 5000]);
  });

  it('두 자리에서 넣을 때 옛 화면과 같다', async () => {
    const seen = await same({ page: START, server: startServer, old: ['ds/ds-request-start.js'],
      load: () => import('../../../frontend/knowledge/request/start'),
      steps: [submit('[data-ds-req-form]'), fill('[data-ds-req-text]', ' 바뀐 값 '), submit('[data-ds-req-form]'),
        submit('[data-ds-req-form]'), click('[data-ds-ask-change]'), fill('[data-ds-ask-input]', '바뀐 내용'),
        click('[data-ds-ask-change]'), submit('[data-ds-req-form]'), click('[data-ds-ask-change]')] });
    expect(seen.sent.length).toBe(4);
    expect(seen.screens[seen.screens.length - 1]).toContain('/brain/requests/7');
  });

  it('목록을 넘길 때마다 옛 화면과 같다', async () => {
    const seen = await same({ page: LIST, server: listServer, old: ['ds/ds-request-list.js'],
      load: async () => (await import('../../../frontend/knowledge/request/list')).startRequestList(find('[data-ds-reqs]')),
      steps: [click('[data-ds-reqs-next]'), click('[data-ds-reqs-prev]'), click('[data-ds-reqs-next]'),
        click('[data-ds-reqs-next]')] });
    expect(seen.screens[seen.screens.length - 1]).toContain('읽지 못했습니다');
  });

  it('관리 칸에서 저장할 때까지 옛 화면과 같다', async () => {
    const gaps = { week: '11월 2주', questions: 4, layers: { common: [{ label: '몰딩', count: 3, wrong: 1, last: '2026-11-12' }] } };
    const seen = await same({ page: ADMIN, server: adminServer,
      old: ['brain-ask-view.js', 'ds/ds-ask-view.js', 'ds/ds-ask-admin.js'],
      load: () => import('../../../frontend/knowledge/ask/admin'),
      steps: [tell({ gaps: null }), tell({ settings: { version: 1, fields: FIELDS }, gaps }),
        click('[data-ds-ask-admin-link]'), submit('[data-ds-ask-settings]'), fill('[name="tokens"]', '열'),
        submit('[data-ds-ask-settings]'), fill('[name="tokens"]', '200'), click('[name="on"]'),
        submit('[data-ds-ask-settings]'), submit('[data-ds-ask-settings]'), click('[name="on"]'),
        submit('[data-ds-ask-settings]'), click('[name="on"]'), submit('[data-ds-ask-settings]')] });
    expect(seen.sent.length).toBeGreaterThanOrEqual(3);
    expect(seen.screens.join('')).toContain('하루 비용 한도가 비어 있어');
  });
});
