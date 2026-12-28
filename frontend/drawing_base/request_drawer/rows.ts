/** 받아 온 줄을 거르고, 차례를 세우고, 묶고, 센다. */
import { group, isAs, kept } from './as';
import { WEEK, type Filters, type Group, type Item } from './item';

/** 마감 알림은 칩이 없다. 끝난 요청은 '끝남' 칩에서만 본다. */
export const CHIPS = ['all', 'urgent', 'factory', 'sales', 'partner', 'as', 'remake', 'done'];
/** 도면을 고쳐 달라는 요청이 오는 곳. */
const REQ_SRC: Record<string, number> = { factory: 1, sales: 1, partner: 1, remake: 1 };

/** 안 본 줄과 미완료 줄의 수. */
export interface Counts {
  unseen: number;
  urgent: number;
  open: number;
  chips: Record<string, number>;
}

function dayMs(ymd: string | null | undefined): number { const p = String(ymd || '').split('-'); return Date.UTC(+p[0]!, +p[1]! - 1, +p[2]!); }

function unfinished(it: Item): boolean { return it.status === 'open' || it.status === 'new'; }

/** 반영 완료 · 요청 취소 · 반려(상태 글이 없다)는 끝난 요청이다. 막 끝낸 AS 는 AS 칸에 남는다. */
function finished(it: Item): boolean { return (it.status === 'done' && !kept(it)) || it.status === 'cancel' || it.status === ''; }

export function isLate(it: Item): boolean { return !!it.late && unfinished(it); }

/** "시공 12/21(월) · D-1". 서버가 영업일로 센 날(dday)을 주면 그 숫자를, 없으면 달력 날 수를 쓴다. */
export function dueLabel(it: Item, today: string): string {
  const t = dayMs(it.due), d = new Date(t);
  const n = typeof it.dday === 'number' ? it.dday : Math.round((t - dayMs(today)) / 86400000);
  const tail = n === 0 ? '오늘' : (n < 0 ? (-n) + '일 지남' : 'D-' + n);
  return '시공 ' + (d.getUTCMonth() + 1) + '/' + d.getUTCDate() + '(' + WEEK[d.getUTCDay()] + ') · ' + tail;
}

/** 시공일이 가까운 것부터, 같은 날은 받은 시각이 새것부터. 시공일이 없는 것은 맨 아래로 간다. */
function byDue(a: Item, b: Item): number {
  if (a.due !== b.due) {
    if (!a.due) return 1;
    if (!b.due) return -1;
    return a.due < b.due ? -1 : 1;
  }
  if (a.at !== b.at) return a.at! < b.at! ? 1 : -1;
  return (b.id || 0) - (a.id || 0);
}

function isUnderChip(it: Item, src: string): boolean {
  if ((src === 'done') !== finished(it)) return false;
  if (src === 'urgent') return !!it.urgent;
  return src === 'all' || src === 'done' || it.src === src;
}

function visible(it: Item, st: Filters): boolean {
  if (!isUnderChip(it, st.src)) return false;
  if (st.unseen && !it.unseen) return false;
  if (st.open && !unfinished(it)) return false;
  return !st.mine || !!it.mine;
}

export function isDateChange(it: Item): boolean { return it.src === 'date'; }

/** 시공일 변경이 맨 위, 그다음 긴급, 그다음 AS 다. 시공일이 지난 것은 미완료만 남긴다. */
export function groups(items: Item[], st: Filters): Group[] {
  let list = items.filter(function (it) { return visible(it, st) && (!it.late || unfinished(it)); }).slice().sort(byDue);
  const out: Group[] = [], urg: Item[] = [], late: Item[] = [], as = group(list, st), dates = list.filter(isDateChange);
  let last: Group | null = null;
  list = list.filter(function (it) { return !isAs(it) && !isDateChange(it); });
  list.forEach(function (it) {
    if (it.urgent) urg.push(it);
    else if (isLate(it)) late.push(it);
  });
  if (dates.length) out.push({ kind: 'date', items: dates });
  if (urg.length) out.push({ kind: 'urgent', items: urg });
  if (as) out.push(as);
  if (late.length) out.push({ kind: 'late', items: late });
  list.forEach(function (it) {
    if (it.urgent || isLate(it)) return;
    const key = it.due || '';
    if (!last || last.due !== key) { last = { kind: key ? 'due' : 'none', due: key, items: [] }; out.push(last); }
    last.items.push(it);
  });
  return out;
}

/** 탭 · 칩 · 머리 줄의 숫자. 끝난 요청은 '끝남' 칩에만 센다. */
export function counts(items: Item[]): Counts {
  const c = { unseen: 0, urgent: 0, open: 0, chips: {} as Record<string, number> };
  CHIPS.forEach(function (k) { c.chips[k] = 0; });
  items.forEach(function (it) {
    if (unfinished(it)) c.open += 1;
    if (!it.unseen) return;
    if (finished(it)) { c.chips.done! += 1; return; }
    c.unseen += 1;
    c.chips.all! += 1;
    if (it.urgent) { c.urgent += 1; c.chips.urgent! += 1; }
    if (c.chips[it.src] !== undefined && it.src !== 'urgent') c.chips[it.src]! += 1;
  });
  return c;
}

export function isFreshRequest(it: Item, afterId: number | null): boolean {
  return !!REQ_SRC[it.src] && it.unseen! && (it.id || 0) > (afterId || 0);
}
