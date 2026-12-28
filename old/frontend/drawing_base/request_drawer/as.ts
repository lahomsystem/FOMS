/** AS 칸의 차례와 머리글. 미완료가 먼저고 완료는 맨 아래다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { WEEK, type Filters, type Group, type Item } from './item';

export function isAs(it: Item): boolean { return it.src === 'as'; }

/** 도면을 보냈지만 아직 [확인]을 누르지 않아 '끝남' 칩으로 가지 않고 AS 칸에 남는 줄. 며칠 남길지는 서버가 정한다. */
export function kept(it: Item): boolean { return isAs(it) && it.status === 'done' && !!it.as_box; }

/** [확인]을 다는 줄. 차수 기록이 없는 알림은 끝났는지 알 수 없어 받은 사람이 치운다. */
export function confirmable(it: Item): boolean { return kept(it) || (isAs(it) && (it.status === 'new' || it.status === 'seen')); }

export function okTitle(it: Item): string { return kept(it) ? '끝남으로 옮깁니다' : '내 목록에서 없앱니다'; }

function rank(it: Item): number {
  if (it.status === 'open' || it.status === 'new') return 0;
  return it.status === 'seen' ? 1 : 2;
}

/** 최근에 보낸 것부터. */
function bySent(a: Item, b: Item): number {
  const sentA = a.sent_at || a.at || '';
  const sentB = b.sent_at || b.at || '';
  if (sentA === sentB) return 0;
  return sentA < sentB ? 1 : -1;
}

/** 방문일이 가까운 것부터. 정해지지 않은 것은 뒤로 간다. */
function byVisit(a: Item, b: Item): number {
  if ((a.visit || '') === (b.visit || '')) return 0;
  if (!a.visit) return 1;
  if (!b.visit) return -1;
  return a.visit < b.visit ? -1 : 1;
}

/** 받은 시각이 새것부터, 같으면 번호가 큰 것부터. */
function byReceived(a: Item, b: Item): number {
  if (a.at !== b.at) return a.at! < b.at! ? 1 : -1;
  return (b.id || 0) - (a.id || 0);
}

function order(a: Item, b: Item): number {
  const ra = rank(a);
  const rb = rank(b);
  if (ra !== rb) return ra - rb;
  return (ra === 2 ? bySent(a, b) : byVisit(a, b)) || byReceived(a, b);
}

/** 보이는 줄 가운데 AS 줄의 묶음. '끝남' 칩에서는 상자 없이 카드만 둔다. AS 가 없으면 null 이다. */
export function group(list: Item[], st: Filters): Group | null {
  const items = list.filter(isAs).sort(order);
  return items.length ? { kind: st.src === 'done' ? 'as-done' : 'as', items: items } : null;
}

export function headHtml(items: Item[]): Html {
  const done = items.filter((it) => it.status === 'done').length;
  const todo = items.length - done;
  return html`<div class="dwrd-as-head">AS 요청${todo ? ` ${todo}건` : ''}${done ? html`<span>완료 ${done}건</span>` : NOTHING}</div>`;
}

export function visitHtml(it: Item): Html {
  const p = String(it.visit || '').split('-');
  const d = p.length === 3 ? new Date(Date.UTC(+p[0]!, +p[1]! - 1, +p[2]!)) : null;
  const text = d && !Number.isNaN(d.getTime())
    ? `방문 ${d.getUTCMonth() + 1}/${d.getUTCDate()}(${WEEK[d.getUTCDay()]})`
    : '방문일 미정';
  return html` · <span class="dwrd-visit">${text}</span>`;
}
