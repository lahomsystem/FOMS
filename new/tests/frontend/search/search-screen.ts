/** 통합 검색 시험이 함께 쓰는 화면. 결과 줄은 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import overlay from '../../../templates/search/overlay.html?raw';
import { need, plainHtml } from '../support/screen';

export const LISTENING = '__FOMS_SEARCH_OVERLAY_BOUND';
export const HISTORY = '/erp/history/';
const RECENT_KEY = 'foms.search.recent.v1';

/** 서버가 채우는 값. 시공팀에게는 이력 화면이 없다. */
const FOR_TEAM = { office: `data-search-history-url="${HISTORY}"`, installer: 'data-search-no-history="1"' };

/** 결과 조각. 조각의 틀(templates/search/results.html)에서 스크립트가 보는 것만 남겼다. */
const ROWS = [1, 2, 3].map((id) => `<li><a href="/erp/orders/${id}" data-search-result><span>주문 ${id}</span></a></li>`).join('');
const RESULTS = `<ul>${ROWS}</ul><a href="${HISTORY}?q=x" data-search-history-fallback><span>전체 결과 보기</span></a>`;

export interface SearchScreen {
  dialog: HTMLDialogElement;
  input: HTMLInputElement;
  opener: HTMLElement;
  results: HTMLElement;
  /** 주소창으로 옮겨 간 곳. */
  went: ReturnType<typeof vi.fn>;
}

/** 검색 창이 있는 화면을 문서에 넣는다. 스크립트는 아직 돌지 않는다. */
export function showScreen(team: keyof typeof FOR_TEAM = 'office'): SearchScreen {
  const filled = overlay.replace(/\{% if current_user[\s\S]*?\{% endif %\}/, FOR_TEAM[team]);
  document.body.innerHTML = `<button data-foms-search-open><i></i></button><a href="/x" data-search-result id="outside">밖</a>${plainHtml(filled)}`;
  const went = vi.spyOn(window.location, 'assign').mockImplementation(() => undefined);
  onTestFinished(() => {
    document.body.innerHTML = '';
    localStorage.clear();
    went.mockRestore();
    delete window.FOMS_ERP_SHELL;
    Reflect.deleteProperty(window, LISTENING);
    Reflect.deleteProperty(window, 'fomsHub');
  });
  return {
    dialog: need<HTMLDialogElement>(document, '#foms-search-overlay'),
    input: need<HTMLInputElement>(document, '#foms-search-input'),
    opener: need(document, '[data-foms-search-open] i'),
    results: need(document, '#foms-search-results'),
    went,
  };
}

/** 시작 파일을 처음부터 돌린다. 문서에 건 것은 시험이 끝나면 떼어 다음 시험까지 남지 않게 한다. */
export async function runScript(): Promise<void> {
  const added = [document, document.body].map((target) => ({ target, spy: vi.spyOn(target, 'addEventListener') }));
  vi.resetModules();
  await import('../../../frontend/search/start');
  const listeners = added.flatMap(({ target, spy }) => spy.mock.calls.map(([name, run]) => ({ target, name, run })));
  added.forEach(({ spy }) => spy.mockRestore());
  onTestFinished(() => { listeners.forEach(({ target, name, run }) => { target.removeEventListener(name, run); }); });
}

/** 스크립트까지 돈 화면에서 검색 창을 연다. */
export async function openSearch(team: keyof typeof FOR_TEAM = 'office'): Promise<SearchScreen> {
  const screen = showScreen(team);
  await runScript();
  screen.opener.click();
  return screen;
}

export function type(input: HTMLInputElement, word: string): void {
  input.value = word;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 서버의 답을 htmx 가 결과 칸에 넣은 것처럼 한다. */
export function answer(results: HTMLElement): void {
  results.innerHTML = RESULTS;
  document.body.dispatchEvent(new CustomEvent('htmx:afterSwap', { bubbles: true, detail: { target: results } }));
}

/** 자판을 누른다. 화면이 브라우저의 기본 일을 막았으면 true 를 준다. */
export function press(input: HTMLInputElement, key: string, more: KeyboardEventInit = {}): boolean {
  return !input.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...more }));
}

/** 진하게 고른 결과가 몇 번째인지. 없으면 -1. */
export function picked(results: HTMLElement): number {
  return Array.from(results.querySelectorAll('[data-search-result]')).findIndex((link) => link.classList.contains('is-active'));
}

export function recentTerms(): string[] {
  return JSON.parse(localStorage.getItem(RECENT_KEY) ?? '[]') as string[];
}

export function keepRecent(...terms: string[]): void {
  localStorage.setItem(RECENT_KEY, JSON.stringify(terms));
}
