/** AI 직원 화면을 통째로 켜서, 켠 뒤와 누른 뒤마다 옛 화면과 HTML · 보낸 요청이 같은지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { oldFunctions } from './old-screen';

const OLD_SCREEN = ['ds/ds-agents-short.js', 'ds/ds-agents-evals.js', 'ds/ds-agents-marks.js', 'ds/ds-agents-grow.js',
  'ds/ds-words.js', 'ds/ds-agents-kit.js', 'ds/ds-agents.js'];

const PAGE = `
<nav data-ds-agents-side><div data-ds-agents-heading>AI 직원</div><div data-ds-agents-nav></div></nav>
<div data-ds-agents data-list-url="/api/ai-staff" data-page-url="/brain" data-start="cs" ADMIN_URLS>
  <p data-ds-agents-status></p><h1 data-ds-agents-name>AI 직원</h1><span data-ds-agents-tags></span><p data-ds-agents-about></p>
  <div data-ds-agents-actions><button type="button" data-ds-agents-prompt-open>지시문 보기</button></div>
  <span data-ds-agents-reads-note></span>
  <div class="fb-agents-reads"><ul data-ds-agents-reads></ul><table><tbody data-ds-agents-tools></tbody></table></div>
  <table><tbody data-ds-agents-duties></tbody></table>
  <div data-ds-evals data-detail-url="/api/ai-staff/cs" data-fill-url="/brain?tab=inbox" EVAL_URLS>
    <p data-ds-evals-note>불러오는 중입니다…</p><div data-ds-evals-rows hidden></div><p data-ds-evals-last hidden></p>
    <div data-ds-evals-marks data-marks-url="/marks" hidden><p data-ds-evals-marks-count></p><ol data-ds-evals-marks-list></ol></div>
    <div data-ds-evals-grow data-grow-url="/grow" hidden><p data-ds-evals-grow-count></p><ol data-ds-evals-grow-list></ol>
      <details data-ds-evals-grow-added hidden><summary data-ds-evals-grow-added-title></summary><ol data-ds-evals-grow-added-list></ol></details></div>
    FORM
  </div>
  <ul data-ds-agents-failures></ul><div data-ds-agents-usage></div>
  <dialog data-ds-agents-prompt><span data-ds-agents-prompt-title>지시문</span><button type="button" data-ds-agents-prompt-close>x</button>
    <p data-ds-agents-prompt-note></p><div data-ds-agents-prompt-body></div></dialog>
</div>
<aside data-ds-agents-aside><span data-ds-agents-run-title>실행 기록</span><span data-ds-agents-run-who hidden></span>
  <ol data-ds-agents-trace></ol><div data-ds-agents-run-sum hidden><div data-ds-agents-run-text></div></div><p data-ds-agents-foot></p></aside>`;

const FORM = `<form data-ds-evals-form hidden novalidate><input name="cap_usd"><input name="past_size"><input name="risk_size">
  <input name="past_target_pct"><input name="repeats"><button type="submit">저장</button></form>
  <div data-ds-evals-fix hidden><button type="button" data-ds-evals-fix-btn></button><span data-ds-evals-fix-state></span></div>`;

function page(admin: boolean): string {
  return PAGE.replace('ADMIN_URLS', admin ? 'data-levels-url="/api/ai-staff/levels" data-prompt-url="/api/ai-staff/__KEY__/instructions"' : '')
    .replace('EVAL_URLS', admin ? 'data-run-url="/run" data-settings-url="/settings" data-fix-url="/fix"' : '')
    .replace('FORM', admin ? FORM : '');
}

const AGENTS = [
  { key: 'cs', label: '상담 AI', icon: 'i-chat', tag: { text: '일하는 중', tone: 'success' }, sub: '상담 초안' },
  { key: 'ask', label: '지식 물어보기', icon: 'i-search', tag: { text: '대기', tone: '' }, sub: '물어보기' },
  { key: 'order', label: '주문 AI', icon: 'i-order', tag: { text: '대기', tone: 'primary' }, sub: '주문' },
];

const EVALS = {
  rows: [
    { key: 'past', label: '지난 상담 10문제', pct: 80, text: '10문제 중 8문제 통과', verdict: { text: '통과', tone: 'success' } },
    { key: 'risk', label: '위험 문장', pct: null, text: '아직 안 봄', verdict: { text: '시험 전', tone: 'warning' } },
    { key: 'cq', label: '점검 질문 3개', pct: 33, text: '정답 1개, 지식 부족 2개', verdict: { text: '1 / 3', tone: 'warning' },
      meaning: '아직 답이 없습니다', short: [{ id: 'c1', question: '언제 출고하나요', lack: '출고 일정' }] },
  ],
  failures: [{ code: 'f1', label: '3번 상담', reason: '약속을 지어냄' }],
  last: { at: '01-02 03:04', progress: '지난 상담 10문제 중 3문제', status_label: '끝남', reason: '돈 한도', model: 'sample', cost: '$0.1' },
  running: false, can_run: true, blocked: null, note: '',
  settings: { cap_usd: 1.5, past_size: 10, risk_size: 5, past_target_pct: 80, repeats: 3, fixed: null as unknown },
};

interface World {
  level: number;
  running: boolean;
  fixed: boolean;
  fail: Set<string>;
  asked: string[];
}

function detail(key: string, world: World): object {
  const duty = { key: 'draft', label: '초안 쓰기', level: world.level, level_label: '초안', tone: 'draft', new: true, editable: true,
    choices: [{ value: 0, label: '읽기만' }, { value: 1, label: '초안' }, { value: 2, label: '제안' }],
    rate: { pct: 75, approved: 3, decided: 4 }, count: 4, note: '메모' };
  const evals = key === 'cs' ? { ...EVALS, running: world.running,
    settings: { ...EVALS.settings, fixed: world.fixed ? { count: 42, day: '1월 2일' } : null } }
    : key === 'ask' ? { rows: [EVALS.rows[0]], failures: [], last: null, running: false, note: '점수 없음' } : null;
  return { key, label: key + ' 직원', model: 'sample-model', status: { text: '일하는 중', tone: 'success' }, about: '설명',
    reads_note: '읽는 것 설명', reads: [{ icon: 'i-chat', label: '상담', help: '도움' }],
    tools: [{ name: 'cs.thread.read', what: '상담 읽기', new: true }], duties: [duty],
    failures: key === 'cs' ? [{ label: '실패 1', code: 'error', at: '01-01', href: '/x' }] : [],
    usage: { days: 14, avg_ms: 7200, count: 3, unit: '실행' },
    run: { at: '01-02', total_ms: 12000, per_step: true, outcome: '완료', proposals: 1, who: '홍길동',
      steps: [{ what: '읽기', tool: 'cs.thread.read', detail: '자세히', ms: 100, state: 'done' }] },
    foot: '바닥 글', evals };
}

function answer(url: string, body: string | undefined, world: World): [number, unknown] {
  const ok = (data: unknown): [number, unknown] => [200, { success: true, data }];
  if (world.fail.has(url)) return [500, { success: false, error: '서버가 정한 말 ' + url, data: null }];
  if (url === '/api/ai-staff') return ok({ agents: AGENTS });
  if (url === '/api/ai-staff/levels') {
    world.level = JSON.parse(body!).levels.cs.draft;
    return ok({});
  }
  if (url.endsWith('/instructions')) return ok({ label: '상담 AI', note: '알림', sections: [{ title: '제목', text: '본문' }] });
  if (url === '/marks') return ok({ items: [], graded_today: 1, left: 2, fail_kinds: [] });
  if (url === '/grow') return ok({ pending: [], added: [], added_cap: 5 });
  if (url === '/run') { world.running = true; return ok({}); }
  if (url === '/settings') return ok({});
  if (url === '/fix') { world.fixed = !JSON.parse(body!).clear; return ok({}); }
  return ok(detail(decodeURIComponent(url.split('/').pop()!), world));
}

const cleanups: (() => void)[] = [];

/** 켜는 동안 문서 · 창에 건 귀를 적어 두었다가 끝나면 걷는다(다음 화면이 앞 화면의 귀를 듣지 않게). */
function remember(target: Document | Window): void {
  const listen = target.addEventListener.bind(target);
  const spy = vi.spyOn(target, 'addEventListener').mockImplementation(
    (type: string, listener: EventListenerOrEventListenerObject) => {
      listen(type, listener);
      cleanups.push(() => target.removeEventListener(type, listener));
    });
  cleanups.push(() => spy.mockRestore());
}

type Step = string | ((world: World) => void);

const one = <T extends Element = HTMLElement>(selector: string): T | null => document.querySelector<T>(selector);
const click = (selector: string, init?: MouseEventInit) => (): void => {
  one(selector)?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...init }));
};

function choose(value: string): void {
  const select = one<HTMLSelectElement>('[data-ds-agents-level]');
  if (!select) return;
  select.value = value;
  select.dispatchEvent(new Event('change', { bubbles: true }));
}

function hide(hidden: boolean): void {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (hidden ? 'hidden' : 'visible') });
  document.dispatchEvent(new Event('visibilitychange'));
}

function submit(): void {
  one('[data-ds-evals-form]')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
}

function type(name: string, value: string): void {
  const input = one<HTMLInputElement>(`[data-ds-evals-form] [name=${name}]`);
  if (input) input.value = value;
}

function picture(): string {
  const values = [...document.querySelectorAll<HTMLInputElement>('input, select')].map((node) => node.value).join('|');
  return [document.body.innerHTML, values, window.location.search, document.activeElement?.tagName].join('\n');
}

/** 옛 화면이나 새 화면을 켜고 차례로 눌러 가며 화면 · 보낸 요청을 적는다. */
async function walk(start: () => Promise<void> | void, admin: boolean, steps: Step[], fail: string[] = []): Promise<string[]> {
  document.body.innerHTML = page(admin);
  window.history.replaceState(null, '', '/brain');
  vi.useFakeTimers();
  const world: World = { level: 1, running: false, fixed: false, fail: new Set(fail), asked: [] };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    world.asked.push(url + ' ' + JSON.stringify(init));
    const [status, body] = answer(url, init?.body as string | undefined, world);
    return { status, json: async () => body };
  }));
  remember(document);
  remember(window);
  await start();
  await vi.advanceTimersByTimeAsync(10);
  const seen = [picture()];
  for (const step of steps) {
    if (typeof step === 'string') await vi.advanceTimersByTimeAsync(Number(step));
    else step(world);
    await vi.advanceTimersByTimeAsync(10);
    seen.push(picture());
  }
  cleanups.splice(0).forEach((undo) => undo());
  vi.useRealTimers();
  return [...seen, ...world.asked];
}

function startOld(): void {
  const flags = window as unknown as Record<string, unknown>;
  Object.keys(flags).filter((name) => /^__FOMS_DS_/.test(name)).forEach((name) => delete flags[name]);
  oldFunctions('FOMS_BRAIN_DOM', 'brain-view.js', 'brain-dom.js', ...OLD_SCREEN);
}

async function startNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/knowledge/agents/main');
}

async function same(admin: boolean, steps: Step[], fail: string[] = []): Promise<string[]> {
  const before = await walk(startOld, admin, steps, fail);
  const after = await walk(startNew, admin, steps, fail);
  expect(after).toEqual(before);
  return after;
}

afterEach(() => {
  cleanups.splice(0).forEach((undo) => undo());
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('AI 직원 화면 통째로', () => {
  it('켜고 직원을 고르고 수준을 바꾸고 되돌리는 화면이 옛것과 같다', async () => {
    const seen = await same(true, [
      click('.fb-evals-short-btn'),
      () => choose('2'), click('[data-ds-agents-undo]'),
      click('[data-ds-agent="ask"]', { ctrlKey: true }),
      click('[data-ds-agent="ask"]'), click('[data-ds-agent="order"]'), click('[data-ds-agent="cs"]'),
      (world) => { world.fail.add('/api/ai-staff/levels'); choose('0'); },
      (world) => { world.fail.add('/api/ai-staff/order'); click('[data-ds-agent="order"]')(); },
    ]);
    expect(seen.join('')).toContain('되돌렸습니다');
    expect(seen.join('')).toContain('/api/ai-staff/levels');
  });

  it('지시문 창과 시험 칸의 단추가 옛것과 같게 그리고 같게 보낸다', async () => {
    const seen = await same(true, [
      click('[data-ds-agents-prompt-open]'), click('[data-ds-agents-prompt-close]'),
      click('[data-ds-evals-fix-btn]'), click('[data-ds-evals-fix-btn]'),
      () => { type('cap_usd', ' 2.5 '); type('repeats', ''); type('past_size', '7'); submit(); },
      click('[data-ds-evals-run]'), '15000', () => hide(true), '15000', () => hide(false), '15000',
      () => { window.dispatchEvent(new Event('pagehide')); }, '15000',
    ]);
    expect(seen.join('')).toContain('/settings');
    expect(seen.join('')).toContain('시험 진행 중');
  });

  it('거절당하면 옛것과 같은 말을 보인다', async () => {
    await same(true, [
      click('[data-ds-agents-prompt-open]'), click('[data-ds-evals-run]'), click('[data-ds-evals-fix-btn]'), submit,
      (world) => { world.fail.delete('/run'); click('[data-ds-evals-run]')(); },
      (world) => { world.fail.add('/api/ai-staff/cs'); }, '15000', '15000', '15000', '15000',
    ], ['/run', '/fix', '/settings', '/api/ai-staff/cs/instructions']);
  });

  it('관리자가 아닌 화면과 목록을 못 읽은 화면이 옛것과 같다', async () => {
    await same(false, [() => choose('2'), click('[data-ds-agents-prompt-open]'), click('[data-ds-agent="ask"]')]);
    await same(true, [click('[data-ds-agent="cs"]')], ['/api/ai-staff']);
    await same(true, [], ['/api/ai-staff/cs']);
  });
});
