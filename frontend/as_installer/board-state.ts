/** AS 기사 목록의 자료와 지금 고른 것. */
import { shiftIso } from '../shell/dates';

export interface AsRow {
  order_id: number;
  customer_name?: string | null;
  /** YYYY-MM-DD. 날짜를 못 잡았으면 비어 있다. */
  visit_date?: string | null;
  visit_time?: string | null;
  completed_date?: string | null;
  round?: number | null;
  region?: string | null;
  dong?: string | null;
  summary?: string | null;
  worker_name?: string | null;
  is_mine?: boolean;
}

export interface Region {
  name: string;
  count: number;
}

export interface Board {
  today?: string;
  week_start?: string;
  week_end?: string;
  rows?: AsRow[];
  regions?: Region[];
}

export interface BoardState {
  board: Board;
  /** 'date' 나 'region'. */
  view: string;
  /** 진행 중이면 'open', 끝낸 AS 면 'done'. */
  state: string;
  /** 지역 이름. 가리지 않으면 'all'. */
  region: string;
  /** YYYY-MM-DD. 날짜 미정을 보고 있으면 'nodate'. */
  day: string;
}

/** 방문일이 지났는데 아직 끝내지 못했다. */
export function isLate(row: AsRow, today: string): boolean {
  return !!row.visit_date && row.visit_date < today && !row.completed_date;
}

export function byTime(a: AsRow, b: AsRow): number {
  return String(a.visit_time || '99').localeCompare(String(b.visit_time || '99'));
}

/** 그 주에서 보여 줄 날. 보던 날, 오늘, AS 가 있는 첫날, 주의 첫날 차례로 고른다. */
export function pickDay(board: Board, seen: string | null): string {
  const today = board.today || '';
  const start = board.week_start || today;
  const end = board.week_end || shiftIso(start, 6);
  const inWeek = (day: string): boolean => day >= start && day <= end;
  if (seen && seen !== 'nodate' && inWeek(seen)) return seen;
  if (inWeek(today)) return today;
  const visits = (board.rows ?? []).map((row) => row.visit_date || '').filter((day) => day && inWeek(day));
  return visits.sort()[0] ?? start;
}
