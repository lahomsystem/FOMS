/** 작업실 PC 첫 화면의 날짜 판을 진짜 템플릿으로 띄우고, 옛 스크립트나 새 엔트리를 싣는다. */
import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';
import template from '../../../templates/drawing_workbench/workbench_board_b4.html?raw';
import type { Meta, ServerRow, Stage } from '../../../frontend/drawing_workbench/list/board-row';
import { need, plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

export const STORE_KEY = 'foms-drawing-board-b4-v2';
export const SWAPPED = 'foms:erp-shell-fragment-swapped';

const NAMES = ['FomsB4Data', 'FomsB4Render', 'FomsB4Actions', 'FomsB4AsSearch', 'openSingleAssignModal', 'fomsHub'];
/** 옛 템플릿이 싣던 차례. */
const OLD = ['data', 'render', 'actions', 'as-search'].map((name) => readFileSync(`static/js/drawing/workbench-board-${name}.js`, 'utf8'));
/** 시험에서는 스크립트와 모양을 템플릿이 싣지 않는다. */
const BOARD = plainHtml(template).replace(/<link[^>]*>|<script[\s\S]*?<\/script>/g, '');

export async function runOld(): Promise<void> {
  await Promise.resolve();
  OLD.forEach((source) => { (new Function(source) as () => void)(); });
}

export async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_workbench/list/board-main');
}

export const BOTH = [['옛', runOld], ['새', runNew]] as const;
export type Run = typeof runOld;

/** 2026년 3월 11일 수요일. 다음 주 수요일은 쉬는 날이다. */
export const META: Meta = {
  today: '2026-03-11',
  weekdays: ['09', '10', '11', '12', '13', '16', '17', '18', '19', '20'].map((day) => `2026-03-${day}`),
  off_days: ['14', '15', '18', '21', '22'].map((day) => `2026-03-${day}`),
  production_count: 12,
  role: 'DRAWING',
  can_assign: true,
};

export function row(id: number, st: Stage, more: Partial<ServerRow> = {}): ServerRow {
  return {
    id, c: `CLAUDE-TEST-${id}`, sales: '홍길동', dr: '김철수', st, as: 0, day: '2026-03-12', sk: '', bd: '2026-03-12', dl: '2026-03-10',
    late: false, r: '1차', f: 2, u: 0, chg: false, pend: 0, mine: false, url: `/erp/drawing-workbench/${id}`, ...more,
  };
}

export const asText = (value: unknown): string => (typeof value === 'string' ? value : JSON.stringify(value));

/** 서버가 그린 판을 만든다. 글로 주면 그대로 적는다. */
export function boardOf(rows: unknown, meta: unknown = META): HTMLElement {
  const holder = document.createElement('div');
  holder.innerHTML = BOARD;
  const root = need(holder, '.b4-root');
  root.setAttribute('data-board-rows', asText(rows));
  root.setAttribute('data-board-meta', asText(meta));
  return root;
}

export interface Page {
  root: HTMLElement;
  /** 스크립트가 옮겨 간 주소. */
  moves: string[];
  /** 눌러서 연 링크의 주소. */
  opened: string[];
}

type Listen = (...args: unknown[]) => void;
/** 문서와 창에 건 듣기를 떼는 일. */
let leaving: (() => void)[] = [];

/** 이제부터 거는 듣기를 적어 두었다가 화면을 치울 때 뗀다. */
function rememberListeners(target: Document | Window): void {
  const add = target.addEventListener.bind(target) as Listen;
  const remove = target.removeEventListener.bind(target) as Listen;
  const spy = vi.spyOn(target as Document, 'addEventListener').mockImplementation((...args: unknown[]) => {
    leaving.push(() => { remove(...args); });
    add(...args);
  });
  leaving.push(() => { spy.mockRestore(); });
}

/** 앞서 띄운 판을 새 탭처럼 치운다. 한 시험에서 판을 여러 번 띄울 때도 앞의 스크립트가 남지 않는다. */
function clearPage(): void {
  leaving.reverse().forEach((leave) => { leave(); });
  leaving = [];
  document.body.innerHTML = '';
  window.sessionStorage.clear();
  NAMES.forEach((name) => { delete (window as unknown as Record<string, unknown>)[name]; });
}

interface Options {
  meta?: unknown;
  /** 이 탭에 저장돼 있던 것. */
  stored?: unknown;
  /** 기기의 시각. */
  now?: Date;
  /** 스크립트를 싣기 바로 전에 할 일. */
  before?: (root: HTMLElement) => void;
}

/** 판을 띄운다. 찾기가 기다리는 시계는 멈춰 두므로, 시험이 돌려야 간다. */
export async function showBoard(run: Run, rows: unknown, { meta = META, stored: saved, now, before }: Options = {}): Promise<Page> {
  const moves: string[] = [];
  const opened: string[] = [];
  clearPage();
  onTestFinished(() => {
    vi.restoreAllMocks();
    clearPage();
    vi.useRealTimers();
  });
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', ...(now ? ['Date' as const] : [])], now });
  if (saved !== undefined) window.sessionStorage.setItem(STORE_KEY, asText(saved));
  rememberListeners(document);
  rememberListeners(window);
  vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { moves.push(url); });
  const root = boardOf(rows, meta);
  document.body.replaceChildren(root);
  document.addEventListener('click', (event) => {
    const link = (event.target as Element).closest('a');
    if (link && !event.defaultPrevented) opened.push(link.getAttribute('href')!);
    if (link) event.preventDefault();
  });
  before?.(root);
  await run();
  return { root, moves, opened };
}

/** 셸처럼 판을 새것으로 갈아 끼우고 알린다. */
export function swapBoard(rows: unknown, meta: unknown = META): HTMLElement {
  const root = boardOf(rows, meta);
  document.body.replaceChildren(root);
  document.dispatchEvent(new Event(SWAPPED));
  return root;
}

export function click(root: ParentNode, selector: string): void { need(root, selector).click(); }

export function type(root: ParentNode, text: string): void {
  const input = need<HTMLInputElement>(root, '[data-b4-q]');
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 밀린 답이 모두 돌아오기를 기다린다. 가짜 시계를 써도 된다. */
export async function answered(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

export const stored = (): unknown => JSON.parse(window.sessionStorage.getItem(STORE_KEY) ?? 'null');

/** 칸마다 선 카드의 번호. 꺼 둔 칸은 없다. */
export function columns(root: ParentNode): Record<string, number[]> {
  return Object.fromEntries(Array.from(root.querySelectorAll('.b4-col'), (column) => [
    column.className.replace('b4-col st-', ''),
    Array.from(column.querySelectorAll('[data-o4]'), (card) => Number(card.getAttribute('data-o4'))),
  ]));
}

export const chosenDay = (root: ParentNode): string | null => need(root, '[data-day][aria-pressed="true"]').getAttribute('data-day');
export const tileCount = (root: ParentNode, day: string): number => parseInt(need(root, `[data-day="${day}"] .b3-n`).textContent, 10);
