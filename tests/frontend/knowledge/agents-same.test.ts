/** AI 직원 화면의 부품 · 점검 질문 줄 · 채점 칸 · 고친 답 칸이 옛 화면과 똑같이 그리고 똑같이 보내는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { startGrow } from '../../../frontend/knowledge/agents/grow';
import * as kit from '../../../frontend/knowledge/agents/kit';
import { startMarks } from '../../../frontend/knowledge/agents/marks';
import { textNode } from '../../../frontend/knowledge/agents/short';
import type { AgentDetail, Duty, Run } from '../../../frontend/knowledge/agents/types';
import { oldFunctions } from './old-screen';

oldFunctions('FOMS_BRAIN_DOM', 'brain-view.js', 'brain-dom.js');
oldFunctions('FOMS_DS_WORDS', 'ds/ds-words.js');
const oldKit = oldFunctions('FOMS_DS_AGENTS_KIT', 'ds/ds-agents-kit.js');
const oldShort = oldFunctions('FOMS_DS_AGENTS_SHORT', 'ds/ds-agents-short.js');

type Draw = Record<string, (...given: never[]) => unknown>;
const newKit = kit as unknown as Draw;
const make = (tag: string): HTMLElement => document.createElement(tag);

const DETAIL = {
  key: 'cs', label: '상담 AI', model: 'sample-model', status: { text: '일하는 중', tone: 'success' }, about: '설명 글',
  reads: [{ icon: 'chat', label: '상담 글', help: '도움 글' }],
  tools: [{ name: 'cs.thread.read', what: '상담 읽기', new: true }, { name: 'no.such', what: '모르는 도구' },
    { name: 'foms:x', what: '전용' }],
} as unknown as AgentDetail;

const DUTIES = [
  { key: 'a', label: '초안 쓰기', editable: true, choices: [{ value: 0, label: '읽기만' }, { value: 1, label: '초안' }], level: 1,
    rate: { pct: 80, approved: 8, decided: 10 }, count: 3, note: '메모', new: true },
  { key: 'b', label: '제안', editable: false, choices: [], level_label: '제안', tone: 'propose', rate: { pct: 10, approved: 1, decided: 10 }, count: null },
  { key: 'c', label: '정리', editable: true, choices: [], level_label: '읽기', tone: '', rate: null, count: 0 },
] as unknown as Duty[];

/** 옛 부품과 새 부품에 같은 자리를 주고 그린 결과를 견준다. */
function both(draw: (screen: Draw, holder: HTMLElement) => void): string {
  const [before, after] = [oldKit as unknown as Draw, newKit].map((screen) => {
    const holder = make('div');
    draw(screen, holder);
    return holder.innerHTML;
  });
  expect(after).toBe(before);
  return after!;
}

const call = (screen: Draw, name: string, ...given: unknown[]): unknown => screen[name]!(...(given as never[]));
const add = (holder: HTMLElement, tag: string): HTMLElement => holder.appendChild(make(tag));

type Ask = { url: string; init: RequestInit | undefined };

/** 옛 스크립트나 새 코드로 칸을 켜고 상담 AI 를 열어 차례로 눌러 보며, 화면과 보낸 요청을 적는다. */
async function walk(start: () => void, frame: string, answers: [number, unknown][], clicks: number[]): Promise<string[]> {
  document.body.innerHTML = frame;
  const asked: Ask[] = [];
  const queue = [...answers];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push({ url, init });
    const [status, body] = queue.length > 1 ? queue.shift()! : queue[0]!;
    return new Response(JSON.stringify(body), { status });
  }));
  const heard: EventListener[] = [];
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject) => {
    heard.push(listener as EventListener);
    listen(type, listener);
  });
  start();
  spy.mockRestore();
  const settle = (): Promise<unknown> => new Promise((done) => setTimeout(done, 5));
  const seen: string[] = [];
  const note = (): void => { seen.push(document.body.innerHTML + String(document.activeElement?.outerHTML)); };
  const open = async (key: string): Promise<void> => {
    document.dispatchEvent(new CustomEvent('ds:agents-detail', { detail: { key } }));
    await settle(); note();
  };
  await open('cs');
  for (const at of clicks) {
    const buttons = document.querySelectorAll('button');
    buttons[at % Math.max(buttons.length, 1)]?.click();
    note();
    await settle(); note();
  }
  await open('order');
  for (const listener of heard) document.removeEventListener('ds:agents-detail', listener);
  return [...seen, JSON.stringify(asked)];
}

const MARKS = `<div data-ds-evals-marks data-marks-url="/marks" hidden><p data-ds-evals-marks-count></p><ul data-ds-evals-marks-list></ul></div>`;
const GROW = `<div data-ds-evals-grow data-grow-url="/grow" hidden><p data-ds-evals-grow-count></p><ul data-ds-evals-grow-list></ul>
  <details data-ds-evals-grow-added><summary data-ds-evals-grow-added-title></summary><ul data-ds-evals-grow-added-list></ul></details></div>`;

const ok = (data: unknown): [number, unknown] => [200, { success: true, data }];
const refused = (code: string, error = ''): [number, unknown] => [409, { success: false, data: { code }, error }];

afterEach(() => vi.unstubAllGlobals());

describe('AI 직원 화면이 옛 화면과 같다', () => {
  it('왼쪽 직원 줄과 머리가 같다', () => {
    for (const selected of [true, false]) {
      both((screen, holder) => {
        holder.appendChild(call(screen, 'navItem', { key: 'cs', icon: 'i-chat', label: '상담 AI', sub: '한 줄',
          tag: { text: '대기', tone: 'draft' } }, selected, '/agents?a=cs') as Node);
      });
    }
    for (const model of ['sample-model', '']) both((screen, holder) => {
      const refs = { name: add(holder, 'h2'), tags: add(holder, 'div'), about: add(holder, 'p') };
      call(screen, 'head', refs, { ...DETAIL, model });
    });
  });

  it('읽는 것과 도구 표가 같다', () => {
    const drawn = both((screen, holder) => {
      const box = add(holder, 'div');
      box.className = 'fb-agents-reads';
      const list = add(box, 'ul');
      const tbody = add(add(box, 'table'), 'tbody');
      call(screen, 'reads', list, tbody, DETAIL);
      call(screen, 'reads', list, tbody, DETAIL);
    });
    expect(drawn).toContain('data-ds-words-more');
  });

  it('할 일 표가 같다', () => {
    both((screen, holder) => { call(screen, 'duties', add(add(holder, 'table'), 'tbody'), DUTIES); });
  });

  it('최근 실패 · 시간 · 비용 줄이 같다', () => {
    const items = [{ label: '하나', href: '/x', code: 'ACTION_FAILED', at: '어제' }, { label: '둘', code: 'send_x' },
      { label: '셋', code: 'zz', at: '' }, { label: '넷' }];
    for (const list of [items, []]) both((screen, holder) => { call(screen, 'failures', add(holder, 'ul'), list); });
    const usages = [{}, { cost: null, cost_days: 14, avg_ms: 7200, count: 2, days: 14, unit: '실행' },
      { cost: '100원', cost_days: 7, avg_ms: null, count: 0, days: 7, unit: '초안' }, { avg_ms: 12500 }];
    for (const data of usages) both((screen, holder) => { call(screen, 'usage', add(holder, 'div'), data); });
    for (const ms of [null, undefined, 0, 950, 9999, 61000]) expect(kit.secs(ms)).toBe(oldKit.secs!(ms));
    for (const code of ['', 'error', 'daily_cap_reached', 'toString']) expect(kit.failureText(code)).toBe(oldKit.failureText!(code));
  });

  it('실행 기록이 같다', () => {
    const run = { at: '12-01 10:00', who: '담당자', per_step: true, total_ms: 5000, outcome: '끝남', proposals: 2,
      steps: [{ state: 'done', what: '읽기', tool: 'cs.thread.read', ms: 100 }, { state: 'wait', what: '대기', tool: 'raw.tool', detail: '자세히' },
        { state: 'odd', what: '모름' }, { state: 'skipped', what: '건너뜀' }, { state: 'warn', what: '검사' }, { state: 'failed', what: '실패' }] };
    const runs = [run, { ...run, at: '', who: '', per_step: false, total_ms: null }, null] as unknown as (Run | null)[];
    for (const value of runs) both((screen, holder) => {
      const refs = { list: add(holder, 'ul'), foot: add(holder, 'p'), title: add(holder, 'h3'), who: add(holder, 'span'),
        sum: add(holder, 'div'), text: add(holder, 'p') };
      call(screen, 'trace', refs, value, value ? '아랫글' : null);
    });
  });

  it('점검 질문 줄이 같다', () => {
    const short = [{ id: 'Q1', question: '배송비', lack: '요금표' }];
    const lines = [{ text: '통과 3개, 지식 부족 1개, 기타', meaning: '뜻', short }, { text: '지식 부족 1개' }, {}, { text: '지식 부족', short }];
    for (const item of lines) for (const url of ['/fill', '/fill?x=1', null]) {
      const [before, after] = [oldShort.textNode!(item, url) as HTMLElement, textNode(item, url)];
      for (const node of [before, after]) document.body.appendChild(node);
      expect(after.outerHTML).toBe(before.outerHTML);
      for (let turn = 0; turn < 2; turn += 1) {
        before.querySelector('button')?.click();
        after.querySelector('button')?.click();
        expect(after.outerHTML).toBe(before.outerHTML);
      }
    }
  });

  it('채점 칸이 같게 그리고 같게 보낸다', async () => {
    const items = [1, 2, 3].map((id) => ({ id, kind: id === 2 ? 'handoff' : 'draft', question: `문의 ${id}`, staff_reply: '답', draft: '초안', handoff: '넘김' }));
    const loaded = ok({ items, fail_kinds: [{ code: 'k1', label: '까닭 하나' }], graded_today: 1, left: 5 });
    const scenes: [[number, unknown][], number[]][] = [
      [[loaded, ok({ graded_today: 2, left: 4 })], [0, 1, 0, 0]],
      [[loaded, refused('EVAL_MARK_GONE'), refused('OTHER', '안 됩니다'), refused('EVAL_MARK_LIMIT', '오늘 끝')], [0, 0, 0]],
      [[loaded, ok({ graded_today: 9, left: 0 })], [3, 0]],
      [[ok({})], [0]],
      [[[500, { success: false }]], []],
    ];
    for (const [answers, clicks] of scenes) {
      delete (window as unknown as Record<string, unknown>).__FOMS_DS_EVAL_MARKS_BOUND;
      const before = await walk(() => { oldFunctions('FOMS_NONE', 'ds/ds-agents-marks.js'); }, MARKS, answers, clicks);
      expect(await walk(startMarks, MARKS, answers, clicks)).toEqual(before);
    }
  });

  it('고친 답 칸이 같게 그리고 같게 보낸다', async () => {
    const codes = ['pass', 'fail_conflict,fail_promise', 'photo,pass', 'x,x', ''];
    const pending = codes.map((code, id) => ({ id, code, question: `문의 ${id}`, draft: '초안', staff: '답' }));
    const loaded = ok({ pending, added: [pending[0]], added_cap: 30 });
    const scenes: [[number, unknown][], number[]][] = [
      [[loaded, ok({}), loaded], [0, 1, 10]],
      [[loaded, refused('EVAL_GROW_GONE', '이미 없습니다'), loaded, refused('OTHER')], [0, 1]],
      [[loaded, refused('EVAL_ADDED_FULL'), ok({})], [0]],
      [[ok({ pending: [], added: [] })], []],
      [[[500, { success: false }]], []],
    ];
    for (const [answers, clicks] of scenes) {
      delete (window as unknown as Record<string, unknown>).__FOMS_DS_EVAL_GROW_BOUND;
      const before = await walk(() => { oldFunctions('FOMS_NONE', 'ds/ds-agents-grow.js'); }, GROW, answers, clicks);
      expect(await walk(startGrow, GROW, answers, clicks)).toEqual(before);
    }
  });
});
