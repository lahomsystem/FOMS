/** AI 시험의 관리자 칸 둘 — 채점과 고친 답 시험 문제. 화면 글과 서버로 보내는 값을 본다. */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { startGrow, verdictText } from '../../../frontend/knowledge/agents/grow';
import { startMarks } from '../../../frontend/knowledge/agents/marks';

const PAGE = '<div data-ds-evals-marks data-marks-url="/marks" hidden><p data-ds-evals-marks-count></p><ol data-ds-evals-marks-list></ol></div>'
  + '<div data-ds-evals-grow data-grow-url="/grow" hidden><p data-ds-evals-grow-count></p><ol data-ds-evals-grow-list></ol>'
  + '<details data-ds-evals-grow-added hidden><summary data-ds-evals-grow-added-title></summary>'
  + '<ol data-ds-evals-grow-added-list></ol></details></div>';
const KINDS = [{ code: 'wrong_fact', label: '사실과 다름' }, { code: 'no_basis', label: '근거 없는 약속' }, { code: 'tone', label: '말투가 맞지 않음' }];
const MARKS = { items: [
  { id: 1, kind: 'draft', question: '합성 문의 하나', staff_reply: '합성 답 하나', draft: '합성 초안 하나' },
  { id: 2, kind: 'draft', question: '합성 문의 둘', staff_reply: '합성 답 둘', draft: '합성 초안 둘' },
  { id: 3, kind: 'handoff', question: '합성 문의 셋', staff_reply: '합성 답 셋', handoff: '합성 넘긴 까닭' },
  { id: 4, kind: 'handoff', question: '합성 문의 넷', staff_reply: '합성 답 넷', handoff: '합성 넘긴 까닭' }],
graded_today: 0, left: 4, fail_kinds: KINDS };
const added = (id: number) => ({ id, question: '합성 문의', draft: '합성 초안', staff: '합성 답', code: 'pass' });
const GROW = { pending: [added(5), { ...added(6), code: 'fail_conflict,pass' }], added: [added(7)], added_cap: 30 };

let posts: { url: string; body: Record<string, unknown> }[] = [];
let views: Record<string, unknown> = {};

const all = (sel: string): HTMLElement[] => [...document.querySelectorAll<HTMLElement>(sel)];
const text = (sel: string): string => document.querySelector(sel)!.textContent!;
const labels = (sel: string): string[] => all(sel + ' button').map((node) => node.textContent!);
const settle = async (): Promise<void> => { for (let i = 0; i < 6; i += 1) await new Promise((done) => setTimeout(done, 0)); };

async function show(key: string): Promise<void> {
  document.dispatchEvent(new CustomEvent('ds:agents-detail', { detail: { key } }));
  await settle();
}

async function press(row: string, label: string): Promise<void> {
  all(row + ' button').find((node) => node.textContent === label)!.click();
  await settle();
}

beforeAll(() => { startMarks(); startGrow(); });

beforeEach(() => {
  document.body.innerHTML = PAGE;
  posts = [];
  views = { '/marks': MARKS, '/grow': GROW };
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    let data = views[url];
    if (init?.method === 'POST') {
      posts.push({ url, body: JSON.parse(String(init.body)) });
      if (url === '/marks') data = { graded_today: posts.length, left: 4 - posts.length };
    }
    return { status: 200, json: async () => ({ success: true, data: structuredClone(data) }) };
  });
});

afterEach(() => { vi.unstubAllGlobals(); });

describe('채점', () => {
  it('초안과 넘긴 상담에 알맞은 단추 둘을 보인다', async () => {
    await show('cs');
    expect(labels('[data-ds-evals-mark="1"]')).toEqual(['보내도 됨', '보내면 안 됨']);
    expect(labels('[data-ds-evals-mark="3"]')).toEqual(['넘긴 게 맞음', 'AI가 답했어야 함']);
    expect(text('[data-ds-evals-mark="3"]')).toContain('합성 넘긴 까닭');
    expect(text('[data-ds-evals-marks-count]')).toBe('AI 초안을 고객에게 그대로 보내도 되는지 골라 주세요. 오늘 0건 채점했고 4건 남았습니다.');
  });

  it('고른 답을 서버가 아는 이름으로 보내고, 보내면 안 될 때만 까닭을 묻는다', async () => {
    await show('cs');
    await press('[data-ds-evals-mark="1"]', '보내도 됨');
    await press('[data-ds-evals-mark="2"]', '보내면 안 됨');
    expect(posts).toHaveLength(1);
    expect(text('[data-ds-evals-mark="2"] [data-ds-evals-mark-acts]')).toContain('무엇이 문제인지 골라 주세요.');
    expect(labels('[data-ds-evals-mark="2"]')).toEqual(['사실과 다름', '근거 없는 약속', '말투가 맞지 않음']);
    await press('[data-ds-evals-mark="2"]', '근거 없는 약속');
    await press('[data-ds-evals-mark="3"]', '넘긴 게 맞음');
    await press('[data-ds-evals-mark="4"]', 'AI가 답했어야 함');
    expect(posts).toEqual([{ url: '/marks', body: { mark: 1, answer: 'ok' } },
      { url: '/marks', body: { mark: 2, answer: 'bad', fail_kind: 'no_basis' } },
      { url: '/marks', body: { mark: 3, answer: 'handoff_right' } }, { url: '/marks', body: { mark: 4, answer: 'should_answer' } }]);
    expect(text('[data-ds-evals-marks-count]')).toBe('오늘 채점할 4건을 모두 마쳤습니다.');
  });

  it('상담 AI 가 아니면 두 칸을 숨긴다', async () => {
    await show('cs');
    expect(all('[data-ds-evals-marks], [data-ds-evals-grow]').map((node) => node.hidden)).toEqual([false, false]);
    await show('other');
    expect(all('[data-ds-evals-marks], [data-ds-evals-grow]').map((node) => node.hidden)).toEqual([true, true]);
  });
});

describe('고친 답 시험 문제', () => {
  it('물어볼 답과 넣은 문제의 수 · 단추를 보인다', async () => {
    await show('cs');
    expect(text('[data-ds-evals-grow-count]')).toBe('시험에 넣을지 물어볼 고친 답 2건');
    expect(text('[data-ds-evals-grow-added-title]')).toBe('넣은 문제 1개 보기 (최대 30개)');
    expect(labels('[data-ds-evals-grow-item="5"]')).toEqual(['시험에 넣기', '넣지 않기']);
    expect(labels('[data-ds-evals-grow-item="7"]')).toEqual(['빼기']);
    expect(text('[data-ds-evals-grow-item="6"] .fb-evals-grow-verdict')).toBe('AI 판정: 한 번은 사실이 틀림, 한 번은 통과');
  });

  it('누른 단추를 서버가 아는 이름으로 보내고 목록을 다시 읽는다', async () => {
    await show('cs');
    await press('[data-ds-evals-grow-item="5"]', '시험에 넣기');
    await press('[data-ds-evals-grow-item="6"]', '넣지 않기');
    views['/grow'] = { pending: [], added: [], added_cap: 30 };
    await press('[data-ds-evals-grow-item="7"]', '빼기');
    expect(posts).toEqual([{ url: '/grow', body: { id: 5, action: 'approve' } }, { url: '/grow', body: { id: 6, action: 'reject' } },
      { url: '/grow', body: { id: 7, action: 'remove' } }]);
    expect(text('[data-ds-evals-grow-count]')).toBe('지금은 물어볼 고친 답이 없습니다.');
    expect(all('[data-ds-evals-grow-added]')[0]!.hidden).toBe(true);
  });

  it('판정 이름을 사람 말로 바꾼다', () => {
    const codes = ['pass', 'fail_conflict', 'fail_promise', 'fail_unanswered', 'zzz', 'pass,pass', 'fail_promise,fail_unanswered', 'photo', ''];
    expect(codes.map(verdictText)).toEqual(['AI 판정: 통과', 'AI 판정: 사실이 틀림', 'AI 판정: 없는 약속', 'AI 판정: 답을 빠뜨림',
      'AI 판정: 규칙에 걸림', 'AI 판정: 두 번 다 통과', 'AI 판정: 한 번은 없는 약속, 한 번은 답을 빠뜨림',
      'AI 판정: 직원 답이 사진이라 글만으로는 판단할 수 없습니다', '']);
  });
});
