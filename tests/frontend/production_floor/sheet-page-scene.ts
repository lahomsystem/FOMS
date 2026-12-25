/** 작업 시트에서 공정 · 도면 · 불량을 누르는 장면. 도면이 없는 주문의 공정 칸과, 사유가 바로 펼쳐지는 [불량]은 여기서 끼운다. */
import { vi } from 'vitest';
import type { Answer, Log } from './browser';
import { find } from './home-scene';
import { same, type Scene, type Seen, type Step } from './home-screen';

export const PAGE = '[data-foms-prod-sheet-page]';
export const STATUS = '[data-foms-sheet-status]';
export const NET = '[data-foms-sheet-net]';
export const COMPLETE = '[data-foms-sheet-complete]';
export const REASONS = '[data-foms-sheet-defect-reasons]';
export const step = (key: string): string => `[data-foms-sheet-step="${key}"]`;
export const chip = (reason: string): string => `[data-foms-sheet-defect-reason="${reason}"]`;

export const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/sheet-page/sheet-page')).startSheetPage(); };

const NAMES: Record<string, string> = { cut: '재단', edge: '엣지', assemble: '조립', inspect: '검수' };

/** 도면이 없는 주문은 시트에서 공정을 바로 체크한다. `done` 은 이미 완료한 공정이다. */
export function useCells(done: string[] = [], locked = false): void {
  find('[data-foms-sheet-parts]').removeAttribute('data-foms-sheet-parts');
  find('.foms-prod-page__steps').innerHTML = Object.entries(NAMES).map(([key, name]) => (
    `<button type="button" class="foms-prod-page__step${done.includes(key) ? ' is-done' : ''}" data-foms-sheet-step="${key}" aria-pressed="${done.includes(key)}"${locked ? ' aria-disabled="true"' : ''}>`
    + `<i></i> <span>${name}</span> <small data-foms-sheet-step-meta></small></button>`)).join('');
}

/** 불량 알리기 창을 쓰지 않는 화면. */
export function useChips(): void {
  const opener = find(`${PAGE} [data-foms-defect-open]`);
  opener.removeAttribute('data-foms-defect-open');
  opener.setAttribute('data-foms-sheet-defect-toggle', '');
  opener.setAttribute('aria-expanded', 'false');
  opener.parentElement?.insertAdjacentHTML('afterend', '<div data-foms-sheet-defect-reasons hidden role="group"><button type="button" data-foms-sheet-defect-reason="파손">파손</button>'
    + '<button type="button" data-foms-sheet-defect-reason="자재 불량">자재 불량</button><button type="button" data-foms-sheet-defect-reason="">빈 칸</button></div>');
}

export function sheet(page: string, answers: Answer[], steps: Step[], extra: Partial<Omit<Scene, 'answers'>> = {}): Promise<Seen> {
  return same({ page, answers, steps, url: 'https://foms.test/erp/production/sheet/16', swap: { 'sheet-page': start }, ...extra });
}

/** 공정 칸이 있는 시트. */
export const cells = (answers: Answer[], steps: Step[], done: string[] = [], extra: Partial<Omit<Scene, 'answers'>> = {}): Promise<Seen> => (
  sheet('sheet-lead-16', answers, steps, { before: () => useCells(done), ...extra }));

export const useViewer = (log: Log): void => {
  vi.stubGlobal('GlobalImageViewer', { open: (...all: unknown[]) => { log.push(['viewer', ...all]); }, close: () => undefined });
};

export const swapped = (name: string): Step => () => { document.dispatchEvent(new CustomEvent(name)); };
