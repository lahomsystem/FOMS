/** 날짜 판의 셈. 단계와 글, 거르기, 날짜 칸 나누기를 맡는다. 그리기는 board-render.ts, 누르기는 board-actions.ts 가 한다. */

export type Stage = 'WAITING' | 'IN_PROGRESS' | 'RETURNED' | 'TRANSFERRED' | 'FINAL_WAIT' | 'READY' | 'PRODUCTION';

/** 서버가 준 줄. 무엇이 담기는지는 서버의 `board_row` 에 적혀 있다. */
export interface ServerRow {
  id: number;
  /** 고객 이름. */
  c: string;
  /** 영업 담당. */
  sales: string;
  /** 도면 담당. */
  dr: string;
  st: Stage;
  /** AS 차수. AS 가 아니면 0 이다. */
  as: number;
  /** 판에 놓을 날. 지방 주문은 상차일, 시공일이 없는 협력사 주문은 희망일이다. */
  day: string;
  /** 놓을 날이 시공일이 아니면 '상차' 나 '희망일'. */
  sk: string;
  /** 진짜 시공일. */
  bd: string;
  /** 도면 마감. */
  dl: string;
  late: boolean;
  /** 회차 글. */
  r: string;
  /** 파일 수. */
  f: number;
  /** 안 읽은 수. */
  u: number;
  /** 주문이 바뀌었다. */
  chg: boolean;
  /** 저장만 하고 아직 보내지 않은 도면 수. */
  pend: number;
  mine: boolean;
  /** 담당이 아니어도 할 일 단추를 보인다. */
  act?: boolean;
  url: string;
  /** 생산으로 넘긴 날. */
  ho?: string;
}

/** 판이 쓰는 줄. 날짜 글을 날짜로 바꾸고, 보는 사람에 맞춰 표시를 더했다. */
export interface Row extends ServerRow {
  cd: Date | null;
  dlD: Date | null;
  bdD: Date | null;
  /** 아직 담당이 없는 주문. */
  free: boolean;
  lateFlag: boolean;
  /** 찾을 때 견주는 글. */
  hay: string;
}

export interface Meta {
  today?: string;
  weekdays?: string[];
  off_days?: string[];
  production_count?: number;
  role?: string;
  can_assign?: boolean;
}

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

export interface Pick {
  list: Row[];
  all: number;
  mineN: number;
}

/** 칸의 차례. 생산 넘김 준비됨은 칸이 따로 없다. */
export const ORDER: Stage[] = ['WAITING', 'IN_PROGRESS', 'RETURNED', 'TRANSFERRED', 'FINAL_WAIT', 'PRODUCTION'];
export const ST: Record<Stage, { k: string; label: string; who: string; team: boolean; btn: string; cls: string }> = {
  WAITING: { k: 'wait', label: '대기중', who: '도면팀 차례 · 담당 정하기', team: true, btn: '담당 지정', cls: 'wait' },
  IN_PROGRESS: { k: 'prog', label: '작업중', who: '도면팀 차례 · 그리기', team: true, btn: '도면 전달', cls: '' },
  RETURNED: { k: 'ret', label: '수정 요청됨', who: '도면팀 차례 · 고쳐서 다시 전달', team: true, btn: '수정 요청 보기', cls: 'ret' },
  TRANSFERRED: { k: 'tra', label: '확정 대기', who: '영업 차례 · 고객 확인 중', team: false, btn: '', cls: '' },
  FINAL_WAIT: { k: 'fin', label: '최종 도면 기다림', who: '도면팀 차례 · 최종 도면 올리기', team: true, btn: '최종 도면 올리기', cls: 'fin' },
  READY: { k: 'rdy', label: '생산 넘김 준비됨', who: '도면팀 차례 · 생산으로 넘기기', team: true, btn: '생산으로 넘기기', cls: 'rdy' },
  PRODUCTION: { k: 'pro', label: '생산 넘어감', who: '생산 차례 · 도면팀 일 끝', team: false, btn: '', cls: '' }
};
export const NEXT: Record<Stage, string> = {
  WAITING: '도면 담당자를 정해 주세요', IN_PROGRESS: '다 그리면 영업에게 보내 주세요', RETURNED: '고친 도면을 다시 보내 주세요',
  TRANSFERRED: '영업이 고객에게 확인받는 중이에요', FINAL_WAIT: '고객 확인이 끝났어요. 최종 도면을 올려 주세요',
  READY: '최종 도면을 다 올렸어요. 생산으로 넘겨 주세요', PRODUCTION: '생산 차례예요. 도면팀 일은 끝났어요'
};
/** 단추를 누른 뒤 아래에 적는 글. 단계는 상세 화면에서만 바꾼다. */
export const MSG: Record<Stage | 'ASSIGN', string> = {
  ASSIGN: '도면 담당자 지정 창을 엽니다.',
  WAITING: '작업실을 엽니다. 담당이 정해지면 그리기를 시작합니다.',
  IN_PROGRESS: '작업실을 엽니다. 다 그리면 [도면 전달]로 영업에게 보냅니다.',
  RETURNED: '작업실을 엽니다. 수정 요청 내용을 보고 도면을 고쳐서 영업에게 다시 보내 주세요.',
  TRANSFERRED: '작업실을 엽니다. 이 단계는 영업이 고객에게 확인받는 중이에요.',
  FINAL_WAIT: '작업실을 엽니다. 최종 도면을 다 올리면 이 칸 맨 위에 \'넘길 준비 됨\' 표시가 붙어요.',
  READY: '작업실을 엽니다. 거기서 [생산으로 넘기기]를 누르면 주문이 생산 단계로 넘어가요.',
  PRODUCTION: '작업실을 엽니다.'
};
/** 지연 표시를 붙이는 단계. 생산 넘김 준비됨은 도면을 다 올려 마감을 지킨 것이라 뺀다. */
const LATE_ST: Partial<Record<Stage, boolean>> = { WAITING: true, IN_PROGRESS: true, RETURNED: true, FINAL_WAIT: true };
const WD = ['일', '월', '화', '수', '목', '금', '토'];
/** 기본값이 바뀌면 끝 번호를 올려 전에 저장한 값을 버린다. */
const STORE_KEY = 'foms-drawing-board-b4-v2';

/** 줄이 서는 칸. 생산 넘김 준비됨은 최종 도면 기다림 칸에 선다. */
export function colOf(r: Row): Stage { return r.st === 'READY' ? 'FINAL_WAIT' : r.st; }

/** 한 칸의 카드. 생산으로 넘길 준비가 된 것이 맨 위고, 그다음은 `sortRows` 의 차례다. */
export function colRows(list: Row[], col: Stage): Row[] {
  return list.filter(function (r) { return colOf(r) === col; }).sort(function (a, b) {
    return (Number(b.st === 'READY') - Number(a.st === 'READY')) || sortRows(a, b);
  });
}

/** 도면팀 일이 끝난 주문. */
export function isDone(r: Row): boolean { return r.st === 'PRODUCTION'; }

export function safeJsonParse<T>(val: string | null, fb: T): T {
  try { return val ? JSON.parse(val) as T : fb; } catch { return fb; }
}

function pad(n: number): string { return String(n).padStart(2, '0'); }

export function iso(d: Date): string { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }

export function parse(s: string | undefined): Date | null {
  if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
  const p = s.split('-').map(Number);
  return new Date(p[0]!, p[1]! - 1, p[2]);
}

/** "12/17(목)" */
export function md(d: Date): string { return (d.getMonth() + 1) + '/' + d.getDate() + '(' + WD[d.getDay()] + ')'; }

export function diff(a: Date, b: Date): number { return Math.round((a.getTime() - b.getTime()) / 86400000); }

function addDays(d: Date, n: number): Date { const x = new Date(d); x.setDate(x.getDate() + n); return x; }

/** 확정 대기인데 저장만 하고 보내지 않은 도면이 있으면 도면팀이 보낼 차례이므로 '작업중' 으로 본다. */
function stageOf(r: ServerRow): Stage {
  return r.st === 'TRANSFERRED' && !r.as && Number(r.pend) > 0 ? 'IN_PROGRESS' : r.st;
}

export function prepare(rows: ServerRow[], meta: Meta): Row[] {
  const sales = meta.role === 'SALES';
  return (Array.isArray(rows) ? rows : []).filter((r) => r && ST[r.st]).map((r) => {
    const st = stageOf(r);
    return {
      ...r,
      st,
      cd: parse(r.day),
      dlD: parse(r.dl),
      bdD: parse(r.bd),
      mine: !!r.mine && (sales || ST[st].team),
      free: !sales && st === 'WAITING' && !r.dr,
      lateFlag: !!r.late && !!LATE_ST[st],
      hay: [r.c, r.id, r.dr, r.sales].join(' ').toLowerCase(),
    };
  });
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
  const isAfter = (day: Date | null, line: Date): boolean => !!day && day > line;
  const base = found(S, all);
  const rows = base.filter((r) => !S.hide[colOf(r)]);
  // 생산으로 넘긴 주문은 도면팀이 늦은 것이 아니므로 지난 칸에 넣지 않는다.
  const isLate = (r: Row): boolean => isAfter(today, keyOf(r) ?? today) && !isDone(r);
  const rest = rows.filter((r) => !isLate(r));
  const weeks = [0, 1].map((week) => weekOf(calendar, week, rest, keyOf, S.key === 'cd'));
  const lists: Record<string, Row[]> = {
    late: rows.filter(isLate),
    later: rows.filter((r) => isAfter(keyOf(r), addDays(monday, 11))),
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

/** 내 일이 먼저고, 그다음은 마감이 빠른 차례다. */
export function sortRows(a: Row, b: Row): number {
  if (a.mine !== b.mine) return a.mine ? -1 : 1;
  const x = a.dlD ? a.dlD.getTime() : 9e15, y = b.dlD ? b.dlD.getTime() : 9e15;
  return x - y;
}

/** 고른 날의 줄. 고른 주문이 그 안에 없으면 내 일, 도면팀 일, 나머지 차례로 첫 줄을 고른다. */
export function pickList(S: State, c: Board): Pick {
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
