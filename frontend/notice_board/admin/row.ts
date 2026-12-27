/** 공지 목록의 한 줄. */
import { el, shortTime } from './parts';

export interface NoticeItem {
  id: number;
  title?: string;
  pinned?: boolean;
  display_mode?: string;
  audience_label?: string;
  created_by_name?: string;
  created_at?: string;
  starts_at?: string | null;
  ends_at?: string | null;
  ack?: { total?: number; acked?: number } | null;
}

const MODE_LABELS: Readonly<Record<string, string>> = { POPUP: '확인 창', LIST: '목록에만' };

function toDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const parsed = new Date(String(value).replace(' ', 'T'));
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function stateOf(item: NoticeItem): { key: string; label: string } {
  const now = new Date();
  const starts = toDate(item.starts_at);
  const ends = toDate(item.ends_at);
  if (starts && starts > now) return { key: 'scheduled', label: '예정' };
  if (ends && ends <= now) return { key: 'ended', label: '끝남' };
  return { key: 'live', label: '게시 중' };
}

/** "본사 전체 + 협력사: 라운즈" 를 칩 두 개로 나눈다. 본사는 보라, 협력사는 하늘색이다. */
function audienceChips(label: string | undefined): HTMLElement {
  const chips = el('span', 'foms-notice-row__chips');
  String(label || '').split(' + ').forEach((part) => {
    const text = part.trim();
    if (!text) return;
    const side = text.startsWith('협력사') ? 'partner' : 'staff';
    chips.appendChild(el('span', `foms-notice-tag foms-notice-tag--${side}`, text));
  });
  return chips;
}

function periodText(item: NoticeItem): string {
  if (!item.starts_at && !item.ends_at) return '기간 없음(계속)';
  const from = item.starts_at ? shortTime(item.starts_at) : '바로';
  const to = item.ends_at ? shortTime(item.ends_at) : '계속';
  return `${from} ~ ${to}`;
}

function link(href: string, text: string, className: string): HTMLAnchorElement {
  const anchor = el('a', className, text);
  anchor.href = href;
  return anchor;
}

function drawBadges(item: NoticeItem): HTMLElement {
  const badges = el('div', 'foms-notice-row__badges');
  if (item.pinned) badges.appendChild(el('span', 'foms-notice-badge foms-notice-badge--pin', '맨 위 고정'));
  const state = stateOf(item);
  badges.appendChild(el('span', `foms-notice-badge foms-notice-badge--${state.key}`, state.label));
  const mode = item.display_mode || '';
  badges.appendChild(el('span', 'foms-notice-badge', MODE_LABELS[mode] || mode));
  return badges;
}

/** 줄의 왼쪽: 상태 · 제목 · 받는 쪽 · 쓴 사람 · 게시 기간. */
function drawMain(item: NoticeItem, page: string): HTMLElement {
  const main = el('div', 'foms-notice-row__main');
  main.appendChild(drawBadges(item));
  main.appendChild(link(`${page}/status`, item.title || '(제목 없음)', 'foms-notice-row__title'));
  const meta = el('div', 'foms-notice-row__meta');
  meta.appendChild(audienceChips(item.audience_label));
  meta.appendChild(el('span', '', `${item.created_by_name || ''} · ${shortTime(item.created_at)}`));
  meta.appendChild(el('span', '', `게시 ${periodText(item)}`));
  main.appendChild(meta);
  return main;
}

function drawActions(item: NoticeItem, page: string): HTMLElement {
  const actions = el('div', 'foms-notice-row__actions');
  actions.appendChild(link(`${page}/status`, '확인 현황', 'foms-notice-btn foms-notice-btn--ghost'));
  actions.appendChild(link(`${page}/edit`, '고치기', 'foms-notice-btn foms-notice-btn--ghost'));
  const remove = el('button', 'foms-notice-btn foms-notice-btn--danger', '지우기');
  remove.type = 'button';
  remove.setAttribute('data-notice-delete', String(item.id));
  remove.setAttribute('data-notice-title', item.title || '');
  actions.appendChild(remove);
  return actions;
}

/** 줄의 오른쪽: 몇 명이 확인했는지와 단추. */
function drawSide(item: NoticeItem, page: string): HTMLElement {
  const side = el('div', 'foms-notice-row__side');
  const total = Number(item.ack?.total) || 0;
  const acked = Number(item.ack?.acked) || 0;
  side.appendChild(el('span', 'foms-notice-row__ack', `확인 ${acked} / ${total}명`));
  const bar = el('progress', 'foms-notice-progress foms-notice-progress--small');
  bar.max = total || 1;
  bar.value = acked;
  side.appendChild(bar);
  side.appendChild(drawActions(item, page));
  return side;
}

/** 공지 하나를 한 줄로 그린다. `pageBase` 는 공지 화면들의 앞 주소다. */
export function drawRow(item: NoticeItem, pageBase: string): HTMLElement {
  const row = el('article', 'foms-notice-row');
  row.setAttribute('data-notice-id', String(item.id));
  const page = `${pageBase}/${item.id}`;
  row.appendChild(drawMain(item, page));
  row.appendChild(drawSide(item, page));
  return row;
}
