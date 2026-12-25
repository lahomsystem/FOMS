/**
 * 찾기 · 지식 목록 · 지식 상세가 함께 쓰는 계산. DOM 은 만지지 않는다.
 *
 * 색은 모두 class 로 고르고(무채색 없음), 이름표는 서버 표시 표(display)에서 읽는다.
 */

import type { Display, LinkInfo, Names } from '../lib/types';
import type { ErpLink, KeyField, LinkGroup, Row } from './types';

/** 상태 꼬리표 — 사용 중 초록(꽉 찬), 초안 파랑 · 은퇴 빨강(옅은 바탕). 회색(무채색)은 쓰지 않는다. */
export const STATUS_TONES: Names = { active: 'f-tag-success', draft: 'f-tag-minimal f-tag-primary', retired: 'f-tag-minimal f-tag-danger' };
/** 위험 등급 꼬리표 — A 초록 · B(가벼움) 주황(옅은 바탕) · B 빨강(꽉 찬). 옅은 빨강은 옅은 초록 · 주황과
 *  색약에서 가려지지 않아 무거운 B 만 꽉 채운다. */
export const GRADE_TONES: Names = { A: 'f-tag-minimal f-tag-success', B_LIGHT: 'f-tag-minimal f-tag-warning', B: 'f-tag-danger' };
/** 확실한 정도 → [아이콘, 색]. */
const CONF_ICONS: Record<string, [string, string]> = { confirmed: ['endorsed', 'f-i-primary'], evidenced: ['small-tick', 'f-i-success'],
                   observed: ['eye-open', 'f-i-warning'] };
/** 쓰인 곳 읽은 쪽 차례 · 이름(상담 초안 · 할 일 제안 · 물어보기 답). */
const READERS: [string, string][] = [['cs_draft', '상담 초안'], ['erp_action', '업무 제안'], ['chatbot', '물어보기 답변']];
const TONES = ['primary', 'success', 'warning', 'danger'];
/** 카드 속성 표에서 빼는 칸 — 제목 · 비슷한 말 · 유효 기간 · 마지막 확인 · 근거 줄에 이미 있다(옛 카드와 같은 규칙). */
const SHOWN_ELSEWHERE = ['payload.pref_label', 'payload.aliases', 'valid_from', 'valid_to', 'checked_at', 'evidence_ref'];

function own<T>(map: Record<string, T> | null | undefined, key: string | null | undefined): T | null {
  return map && Object.prototype.hasOwnProperty.call(map, key as string) ? map[key as string] as T : null;
}

/** 수 글 — 세 자리마다 쉼표(1204 → '1,204'). 수가 아니면 '0'. */
export function num(value: unknown): string {
  const n = Math.round(Number(value) || 0);
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/** 표시 표의 이름(없으면 값 그대로, 빈 값은 '—'). */
export function label(display: Display | null | undefined, table: keyof Display, value: string | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—';
  return own((display || {})[table] as Names | undefined, value) || String(value);
}

/** 'YYYY-MM-DD' → 'MM-DD'(꼴이 아니면 그대로). */
export function shortDay(day: unknown): string {
  const s = String(day || '');
  return /^\d{4}-\d{2}-\d{2}$/.test(s) ? s.slice(5) : s;
}

interface Due {
  text: string;
  warn: boolean;
}

/** 다시 볼 날 칸 — {text, warn}. 지났으면 'MM-DD 지남'(주황), 없으면 '—'. */
export function dueText(item: Pick<Row, 'stale_after' | 'stale'> | null | undefined): Due {
  const day = item && item.stale_after;
  if (!day) return { text: '—', warn: false };
  return item.stale ? { text: shortDay(day) + ' 지남', warn: true } : { text: String(day), warn: false };
}

interface Flag {
  text: string;
  cls: string;
}

export interface RowModel {
  key: string;
  name: string;
  type: string;
  typeLabel: string;
  icon: string;
  team: string;
  brand: string;
  status: string;
  statusCls: string;
  conf: string;
  confIcon: string;
  confCls: string;
  grade: string;
  gradeCls: string;
  used: string;
  checked: string;
  due: Due;
  flags: Flag[];
}

/** '수정 대기 N' · '엇갈림 N'(수를 모르는 옛 답이면 '확인 필요' 하나). */
function flagsOf(it: Partial<Row>): Flag[] {
  const flags: Flag[] = [];
  const warn = 'f-tag-minimal f-tag-warning';
  if (Number(it.open_changes) > 0) flags.push({ text: '수정 대기 ' + num(it.open_changes), cls: warn });
  if (Number(it.conflicts) > 0) flags.push({ text: '엇갈림 ' + num(it.conflicts), cls: warn });
  if (it.needs_check && !flags.length) flags.push({ text: '확인 필요', cls: warn });
  return flags;
}

type Marks = Pick<RowModel, 'status' | 'statusCls' | 'conf' | 'confIcon' | 'confCls' | 'grade' | 'gradeCls'>;

/** 상태 · 확실한 정도 · 위험 등급의 글과 색. */
function marksOf(it: Partial<Row>, display: Display | null | undefined): Marks {
  const conf = own(CONF_ICONS, it.confidence) || ['circle', 'f-i-muted'];
  return {
    status: label(display, 'statuses', it.status), statusCls: own(STATUS_TONES, it.status) || 'f-tag-minimal f-tag-primary',
    conf: label(display, 'confidences', it.confidence), confIcon: conf[0], confCls: conf[1],
    grade: it.grade ? label(display, 'grades', it.grade) : '—', gradeCls: it.grade ? own(GRADE_TONES, it.grade) || '' : ''
  };
}

/** 유형의 이름표와 아이콘. */
function typeOf(type: string | undefined, display: Display | null | undefined,
                icons: Names | null | undefined): Pick<RowModel, 'type' | 'typeLabel' | 'icon'> {
  const info = own((display || {}).types, type);
  return { type: String(type || ''), typeLabel: info ? info.label : String(type || ''), icon: own(icons, type) || 'circle' };
}

/** 표 줄 하나의 모양 — 글은 이름표로, 색은 class 로(인라인 스타일 없음). */
export function rowModel(item: Partial<Row> | null | undefined, display?: Display | null, icons?: Names | null): RowModel {
  const it: Partial<Row> = item || {};
  return {
    key: String(it.key || ''), name: String(it.name || it.key || ''), ...typeOf(it.type, display, icons),
    team: label(display, 'layers', it.layer), brand: label(display, 'brands', it.brand), ...marksOf(it, display),
    used: num(it.usage_count), checked: it.checked_at || '—', due: dueText(it as Row), flags: flagsOf(it)
  };
}

/** 처음 고를 유형 — 주소의 유형, 없으면 차례(type_order)에서 지식이 있는 첫 유형, 그것도 없으면 첫 유형. */
export function pickStartType(start: string | null | undefined, counts: Record<string, number> | null | undefined,
                              order: string[] | null | undefined): string {
  const list = order || [];
  if (start && list.indexOf(start) >= 0) return start;
  for (let i = 0; i < list.length; i += 1) if (Number((counts || {})[list[i] as string]) > 0) return list[i] as string;
  return list[0] || '';
}

/** 미리 보기 자리 글 — '10개 중 4'(줄이 없으면 빈 글). */
export function previewPos(index: number, total: unknown): string {
  const n = Number(total) || 0;
  return n && index >= 0 ? num(n) + '개 중 ' + (index + 1) + '번째' : '';
}

/** 앞 · 다음 줄 — 범위를 넘으면 -1. */
export function stepIndex(index: number, step: number, total: number): number {
  const next = Number(index) + Number(step);
  return next >= 0 && next < Number(total) ? next : -1;
}

/** 쓰인 곳 막대 셋 — [{key, label, n, pct}] (pct = 가장 큰 쪽을 100 으로, 정수). */
export function usageBars(byReader: Record<string, number> | null | undefined): { key: string; label: string; n: number; pct: number }[] {
  const counts = READERS.map(function (r) { return Math.max(0, Number((byReader || {})[r[0]]) || 0); });
  const top = Math.max.apply(null, counts);
  return READERS.map(function (r, i) {
    const n = counts[i] as number;
    return { key: r[0], label: r[1], n: n, pct: top ? Math.round(n * 100 / top) : 0 };
  });
}

/** 쓰인 곳 최근 줄 상태 꼬리표 class(서버 색 갈래 — 모르는 갈래는 파랑). */
export function toneCls(tone: string): string {
  return 'f-tag-minimal f-tag-' + (TONES.indexOf(tone) >= 0 ? tone : 'primary');
}

/** 이어진 ERP 물건 한 줄 → {icon, text, note}. 걸린 공정 단계는 단계 아이콘, 그 밖은 물건(주문 품목) 아이콘. */
export function erpChip(link: ErpLink | null | undefined): { icon: string; text: string; note: string } {
  const l: ErpLink = link || {};
  return { icon: l.rel === 'at_step' ? 'timeline-bar-chart' : 'cube',
           text: (l.type_label ? l.type_label + ' · ' : '') + String(l.label || ''), note: String(l.note || '') };
}

interface LinkSummary {
  rows: { kind: string; label: string; n: number }[];
  total: number;
}

/** 카드 연결 묶음 → [{kind, label, n}] (서버가 카드 주인 유형으로 붙인 g.label, 없으면 방향에 맞는 이름 — out · in) + 합. */
export function linkSummary(groups: LinkGroup[] | null | undefined, display: Display | null | undefined): LinkSummary {
  const rows = (groups || []).map(function (g) {
    const info = own<LinkInfo>((display || {}).links, g.kind);
    const name = g.label ? String(g.label) : info ? (g.direction === 'in' ? info['in'] : info.out) : String(g.kind || '');
    return { kind: g.kind, label: name, n: Number(g.count) || 0 };
  });
  return { rows: rows, total: rows.reduce(function (sum, r) { return sum + r.n; }, 0) };
}

/** 카드의 눈에 띄는 칸 가운데 미리 보기에 보일 것(다른 줄에 있는 칸은 뺀다) — 앞 limit 개. */
export function keyFields(fields: KeyField[] | null | undefined, limit?: number): KeyField[] {
  return (fields || []).filter(function (f) { return SHOWN_ELSEWHERE.indexOf(f.path) < 0; })
    .slice(0, limit === undefined ? 3 : limit);
}

/** 지식 표 아래 쪽 글 — '1,204개 중 1–10 (쓰인 횟수 많은 순)'. 0 개면 '0개'. */
export function pagerText(page: unknown, perPage: unknown, total: unknown, sortLabel?: string): string {
  const count = Math.max(0, Number(total) || 0);
  if (!count) return '0개';
  const size = Math.max(1, Number(perPage) || 1);
  const from = (Math.max(1, Number(page) || 1) - 1) * size + 1;
  const to = Math.min(count, from + size - 1);
  return num(count) + '개 중 ' + from + '–' + to + (sortLabel ? ' (' + sortLabel + ')' : '');
}

/** 주소 물음 글 — 찾기면 ?tab=search(&q=), 지식 표면 ?tab=table&type=(유형이 없으면 모든 유형 표 = ?tab=search). */
export function pageQuery(mode: string, value: string | null | undefined): string {
  if (mode === 'table' && value) return '?tab=table&type=' + encodeURIComponent(value);
  if (mode === 'table') return '?tab=search';
  const q = String(value || '').trim();
  return '?tab=search' + (q ? '&q=' + encodeURIComponent(q) : '');
}
