/** AS 기사 목록 화면 그리기. 날짜별 칸과 지역별 칸을 함께 그려 두고 고른 쪽만 보인다. */
import { parseDay, shiftIso, weekdayOf } from '../shell/dates';
import { html, setHtml } from '../shell/html';
import type { Html } from '../shell/html';
import { dayGroupHtml, groupHtml } from './board-rows';
import { byTime, isLate } from './board-state';
import type { AsRow, Board, BoardState } from './board-state';

const WEEK = [0, 1, 2, 3, 4, 5, 6];

function part(root: HTMLElement, name: string): HTMLElement {
  return root.querySelector(`[data-asi-${name}]`) as HTMLElement;
}

function weekDayHtml(iso: string, { board, day }: BoardState): Html {
  const rows = (board.rows ?? []).filter((row) => row.visit_date === iso);
  const late = rows.some((row) => isLate(row, board.today || ''));
  const date = parseDay(iso);
  return html`<button type="button" class="asi-wd${iso === day ? ' on' : ''}${late ? ' late' : ''}" data-asi-day="${iso}">
    ${date && weekdayOf(date)}<b>${date?.getDate()}</b><div class="asi-dots">${rows.length ? html`<i></i>` : ''}</div>
  </button>`;
}

/** 날짜 미정인 AS 와, 지난 주까지 못 끝낸 AS. 끝낸 AS 를 볼 때는 못 끝낸 것이 없다. */
function leftover({ board, state }: BoardState): { undated: AsRow[]; older: AsRow[] } {
  const rows = board.rows ?? [];
  const start = board.week_start || '';
  return {
    undated: rows.filter((row) => !row.visit_date),
    older: state === 'done' ? [] : rows.filter((row) => row.visit_date && row.visit_date < start),
  };
}

function rowsOf(rows: readonly AsRow[], day: string): AsRow[] {
  return rows.filter((row) => row.visit_date === day).sort(byTime);
}

function leftoverHtml(undated: AsRow[], older: AsRow[], today: string): Html {
  const days = Array.from(new Set(older.map((row) => row.visit_date || ''))).sort();
  return html`${groupHtml('날짜 미정', undated, today, 'date')}${days.map((day) => dayGroupHtml(day, rowsOf(older, day), today))}`;
}

function renderDate(root: HTMLElement, state: BoardState): void {
  const { board, day } = state;
  const today = board.today || '';
  const { undated, older } = leftover(state);
  part(root, 'nodate').hidden = !(undated.length || older.length);
  part(root, 'nodate-text').textContent = `날짜 미정 AS ${undated.length}건${older.length ? ` · 지난 주 못 끝낸 AS ${older.length}건` : ''}`;
  const list = day === 'nodate' ? leftoverHtml(undated, older, today) : dayGroupHtml(day, rowsOf(board.rows ?? [], day), today);
  setHtml(part(root, 'days'), list);
  part(root, 'day-empty').hidden = !!list.text;
  const start = board.week_start || today;
  setHtml(part(root, 'week'), html`${WEEK.map((i) => weekDayHtml(shiftIso(start, i), state))}`);
}

function chipHtml(value: string, label: string, count: number, picked: string): Html {
  return html`<button type="button" class="asi-rchip${value === picked ? ' on' : ''}" data-asi-region="${value}">${label} <b>${count}</b></button>`;
}

function regionHtml(name: string, { rows, today }: Board): Html {
  const here = (rows ?? []).filter((row) => (row.region || '그 밖') === name)
    .sort((a, b) => String(a.visit_date || '9999').localeCompare(String(b.visit_date || '9999')) || byTime(a, b));
  return groupHtml(name, here, today || '', 'region');
}

function renderRegion(root: HTMLElement, { board, region }: BoardState): void {
  const regions = board.regions ?? [];
  const chips = regions.map(({ name, count }) => chipHtml(name, name, Number(count) || 0, region));
  setHtml(part(root, 'regions'), html`${chipHtml('all', '전체', (board.rows ?? []).length, region)}${chips}`);
  const shown = regions.filter(({ name }) => region === 'all' || region === name);
  const list = html`${shown.map(({ name }) => regionHtml(name, board))}`;
  setHtml(part(root, 'region-list'), list);
  part(root, 'region-empty').hidden = !!list.text;
}

export function render(root: HTMLElement, state: BoardState): void {
  root.querySelectorAll<HTMLElement>('[data-asi-view]').forEach((tab) => tab.classList.toggle('on', tab.dataset.asiView === state.view));
  root.querySelectorAll<HTMLElement>('[data-asi-panel]').forEach((panel) => { panel.hidden = panel.dataset.asiPanel !== state.view; });
  root.querySelectorAll<HTMLElement>('[data-asi-state]').forEach((tab) => tab.classList.toggle('on', tab.dataset.asiState === state.state));
  if (state.state === 'open') part(root, 'open-count').textContent = String((state.board.rows ?? []).length);
  renderDate(root, state);
  renderRegion(root, state);
}
