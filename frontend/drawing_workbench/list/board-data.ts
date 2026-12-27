/** 날짜 판의 셈. 고른 것을 기억하고, 줄을 거르고, 날짜 칸에 나눈다. 그리기는 board-render.ts, 누르기는 board-actions.ts 가 한다. */
import { addDays, colOf, isDone, iso, ORDER, parse, sortRows, ST, type Meta, type Row } from './board-row';

/** 직원이 고른 것. 탭을 닫을 때까지 남는다. 찾는 글만 남기지 않는다. */
export interface State {
  /** 날짜 줄의 기준. 'dl' 은 도면 마감일, 'cd' 는 시공일이다. */
  key: string;
  hide: Record<string, boolean>;
  mine: boolean;
  b3mine: boolean;
  q: string;
  day: string;
  sel: number | null;
}

interface Tile {
  id: string;
  date: Date;
  off: boolean;
  today: boolean;
  past: boolean;
}

interface Week {
  tiles: Tile[];
  weekend: { id: string; list: Row[]; show: boolean };
}

/** 날짜 칸에 나눠 담은 결과. */
export interface Board {
  today: Date;
  todayIso: string;
  weeks: Week[];
  /** 칸마다의 건수. 꺼 둔 칸도 센다. */
  counts: Record<string, number>;
  lateRows: Row[];
  laterRows: Row[];
  noneRows: Row[];
  dayRows: (id: string) => Row[];
}

export interface Picked {
  list: Row[];
  all: number;
  mineN: number;
}

/** 기본값이 바뀌면 끝 번호를 올려 전에 저장한 값을 버린다. */
const STORE_KEY = 'foms-drawing-board-b4-v2';

export function safeJsonParse<T>(val: string | null, fb: T): T {
  try { return val ? JSON.parse(val) as T : fb; } catch { return fb; }
}

function defaultState(): State {
  return { key: 'cd', hide: {}, mine: false, b3mine: false, q: '', day: '', sel: null };
}

export function loadState(): State {
  const s = defaultState();
  try {
    const saved = safeJsonParse<Partial<State> | null>(window.sessionStorage.getItem(STORE_KEY), null);
    if (saved && typeof saved === 'object') {
      if (saved.key === 'dl' || saved.key === 'cd') s.key = saved.key;
      if (saved.hide && typeof saved.hide === 'object') s.hide = saved.hide;
      s.mine = !!saved.mine;
      s.b3mine = !!saved.b3mine;
      s.day = typeof saved.day === 'string' ? saved.day : '';
      s.sel = typeof saved.sel === 'number' ? saved.sel : null;
    }
  } catch { /* 저장소를 쓰지 못하면 기본값으로 연다 */ }
  return s;
}

export function saveState(s: State): void {
  try {
    window.sessionStorage.setItem(STORE_KEY, JSON.stringify(
      { key: s.key, hide: s.hide, mine: s.mine, b3mine: s.b3mine, day: s.day, sel: s.sel }));
  } catch { /* 저장하지 못해도 판은 그린다 */ }
}

/**
 * 처음에 고를 칸. 지난 칸에 도면팀이 할 일이 있으면 그 칸이다.
 * 없으면 오늘부터 처음으로 일이 있는 칸, 모두 비었으면 오늘부터 처음으로 일하는 날이다. 생산으로 넘긴 주문은 일로 치지 않는다.
 */
function firstDay(weeks: Week[], lateRows: Row[], dayRows: Board['dayRows']): string {
  if (lateRows.some((r) => ST[r.st].team)) return 'late';
  const openTiles = (w: Week): string[] => w.tiles.filter((t) => !t.off && !t.past).map((t) => t.id);
  const filled = weeks.flatMap((w) => (w.weekend.show ? [...openTiles(w), w.weekend.id] : openTiles(w)))
    .find((id) => dayRows(id).some((r) => !isDone(r)));
  return filled || weeks.flatMap(openTiles)[0] || 'late';
}

/** 날짜 줄의 달력. 이번 주 월요일부터 두 주다. */
interface Calendar {
  today: Date;
  monday: Date;
  weekdays: Date[];
  isOff: (day: Date) => boolean;
}

function calendarOf(meta: Meta): Calendar {
  const today = parse(meta.today) || new Date();
  const offDays = new Set(meta.off_days || []);
  const weekdays = (meta.weekdays || []).map(parse).filter((day): day is Date => !!day);
  return {
    today,
    weekdays,
    monday: weekdays[0] || addDays(today, -((today.getDay() + 6) % 7)),
    isOff: (day) => day.getDay() === 0 || day.getDay() === 6 || offDays.has(iso(day)),
  };
}

function tilesOf({ today, monday, weekdays, isOff }: Calendar, week: number): Tile[] {
  const todayIso = iso(today);
  return [0, 1, 2, 3, 4].map((i) => {
    const date = weekdays[week * 5 + i] || addDays(monday, week * 7 + i);
    const id = iso(date);
    return { id, date, off: isOff(date), today: id === todayIso, past: date < today && id !== todayIso };
  });
}

type KeyOf = (row: Row) => Date | null;

/** 한 주의 칸. 토 · 일과 쉬는 날에 놓인 주문은 '주말' 칸에 모은다. `rest` 는 지난 칸에 넣고 남은 줄이다. */
function weekOf(calendar: Calendar, week: number, rest: Row[], keyOf: KeyOf, isWeekendShown: boolean): Week {
  const from = addDays(calendar.monday, week * 7);
  const to = addDays(from, 6);
  const list = rest.filter((r) => {
    const day = keyOf(r);
    return day && day >= from && day <= to && calendar.isOff(day);
  });
  return { tiles: tilesOf(calendar, week), weekend: { id: `we${week}`, list, show: isWeekendShown || list.length > 0 } };
}

/** '내 할 일만' 과 찾는 글로 거른다. */
function found(S: State, all: Row[]): Row[] {
  const q = (S.q || '').trim().toLowerCase();
  return all.filter((r) => (!S.mine || r.mine || r.free) && (!q || r.hay.includes(q)));
}

function dayIds(weeks: Week[]): string[] {
  return ['late', 'later', 'none', ...weeks.flatMap((w) => [
    ...w.tiles.filter((t) => !t.off).map((t) => t.id), ...(w.weekend.show ? [w.weekend.id] : []),
  ])];
}

/** 줄을 날짜 칸에 나눈다. 고른 날이 판에 없으면 처음에 고를 칸으로 바꾼다. */
export function compute(S: State, all: Row[], meta: Meta): Board {
  const calendar = calendarOf(meta);
  const { today, monday, isOff } = calendar;
  const keyOf: KeyOf = (r) => (S.key === 'dl' ? r.dlD : r.cd);
  const lastDay = addDays(monday, 11);
  const base = found(S, all);
  const rows = base.filter((r) => !S.hide[colOf(r)]);
  // 생산으로 넘긴 주문은 도면팀이 늦은 것이 아니므로 지난 칸에 넣지 않는다.
  const isLate = (r: Row): boolean => {
    const day = keyOf(r);
    return !!day && day < today && !isDone(r);
  };
  const rest = rows.filter((r) => !isLate(r));
  const weeks = [0, 1].map((week) => weekOf(calendar, week, rest, keyOf, S.key === 'cd'));
  const lists: Record<string, Row[]> = {
    late: rows.filter(isLate),
    later: rows.filter((r) => (keyOf(r) ?? lastDay) > lastDay),
    none: rows.filter((r) => !keyOf(r)),
    we0: weeks[0]!.weekend.list,
    we1: weeks[1]!.weekend.list,
  };
  const isOn = (day: Date | null, id: string): boolean => !!day && iso(day) === id && !isOff(day);
  const dayRows = (id: string): Row[] => lists[id] ?? rest.filter((r) => isOn(keyOf(r), id));
  if (!dayIds(weeks).includes(S.day)) S.day = firstDay(weeks, lists.late!, dayRows);
  const counts = Object.fromEntries(ORDER.map((st) => [st, base.filter((r) => colOf(r) === st).length]));
  return { today, todayIso: iso(today), weeks, counts, lateRows: lists.late!, laterRows: lists.later!, noneRows: lists.none!, dayRows };
}

/** 고른 날의 줄. 고른 주문이 그 안에 없으면 내 일, 도면팀 일, 나머지 차례로 첫 줄을 고른다. */
export function pickList(S: State, c: Board): Picked {
  let list = c.dayRows(S.day);
  const all = list.length;
  const mineN = list.filter(function (r) { return r.mine || r.free; }).length;
  if (S.b3mine) list = list.filter(function (r) { return r.mine || r.free; });
  const has = list.some(function (r) { return r.id === S.sel; });
  if (!has) {
    const work = list.filter(function (r) { return !isDone(r); });
    const f = list.filter(function (r) { return r.mine || r.free; }).sort(sortRows)[0]
      || work.slice().sort(sortRows)[0] || list.slice().sort(sortRows)[0];
    S.sel = f ? f.id : null;
  }
  return { list: list, all: all, mineN: mineN };
}
