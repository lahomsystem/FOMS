/** 목록의 주소를 만들고, 단계 칸과 거르기를 누르면 그 주소로 옮겨 간다. */
import type { Listen } from './listen';

const STAGE = '.dw-process-map .erp-pro-pipeline__stage';
const SUBMIT_DELAY_MS = 300;

let filterSubmitTimeout: number | undefined;

function currentParams(): URLSearchParams {
  return new URLSearchParams(window.location.search);
}

/** 같은 칸을 거듭 누르면 오름차순 · 내림차순 · 정렬 없음으로 돈다. */
export function buildSortUrl(field: string): string {
  const params = currentParams();
  const currentSort = params.get('sort') || '';
  if (currentSort === field) params.set('sort', '-' + field);
  else if (currentSort === '-' + field) params.delete('sort');
  else params.set('sort', field);
  params.delete('page');
  return params.toString();
}

export function buildPageUrl(page: number): string {
  const params = currentParams();
  if (page > 1) params.set('page', String(page));
  else params.delete('page');
  return params.toString();
}

/** 단계와 빠른 거르기는 겹쳐 걸지 않으므로 빠른 거르기를 모두 지우고 첫 쪽으로 간다. */
function goWithout(params: URLSearchParams, chosen: string | null): void {
  ['unread', 'due_today', 'overdue', 'page'].forEach((name) => { params.delete(name); });
  if (chosen) params.set(chosen, '1');
  window.location.href = window.location.pathname + '?' + params.toString();
}

export function navigatePipelineStatus(status: string): void {
  const params = currentParams();
  const trimmed = status.trim();
  if (trimmed) params.set('status', trimmed);
  else params.delete('status');
  goWithout(params, null);
}

export function navigatePipelineQuickFilter(filterType: string): void {
  goWithout(currentParams(), filterType === 'unread' || filterType === 'overdue' ? filterType : null);
}

/** 단추처럼 눌리는 칸에서 누름으로 치는 글쇠. */
export function isPressKey(e: KeyboardEvent): boolean {
  return e.key === 'Enter' || e.key === ' ';
}

/** 누른 자리가 단계나 빠른 거르기 칸이면 옮겨 가는 일을 돌려준다. */
function moveOf(e: Event): (() => void) | null {
  const target = e.target as Element;
  const statusStage = target.closest<HTMLElement>(`${STAGE}[data-status]`);
  if (statusStage) return () => navigatePipelineStatus(statusStage.dataset.status || '');
  const filterStage = target.closest<HTMLElement>(`${STAGE}[data-filter]`);
  if (filterStage) return () => navigatePipelineQuickFilter(filterStage.dataset.filter || '');
  return null;
}

export function bindPipelineDelegation(): void {
  document.addEventListener('click', (e) => { moveOf(e)?.(); }); // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
  document.addEventListener('keydown', (e) => { // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
    const move = isPressKey(e) && moveOf(e);
    if (!move) return;
    e.preventDefault();
    move();
  });
}

function submitFormOf(control: HTMLElement): void {
  control.closest('form')?.submit();
}

/** 거르기 칸을 바꾸면 스스로 조회한다. 스위치는 잇달아 누를 수 있어 잠깐 기다린다. */
export function bindFilterForm(listen: Listen): void {
  document.querySelectorAll<HTMLElement>('.auto-submit-checkbox').forEach((checkbox) => {
    listen(checkbox, 'change', () => {
      window.clearTimeout(filterSubmitTimeout);
      filterSubmitTimeout = window.setTimeout(() => submitFormOf(checkbox), SUBMIT_DELAY_MS);
    });
  });
  const statusSelect = document.querySelector<HTMLElement>('select[name="status"]');
  if (statusSelect) listen(statusSelect, 'change', () => submitFormOf(statusSelect));
}
