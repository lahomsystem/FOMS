/**
 * 물어보기 화면의 순수 계산 — DOM 을 만지지 않는다.
 *
 * - 내 질문 목록 한 줄(글 · 아래 줄 · 아이콘 · 때).
 * - 답 머리 꼬리표(모름 · 주문 읽기) · 확신 색 · 주문 근거 칩 · 물은 줄(이름 · 때 · 서버가 센 가린 곳 수).
 * - '이 답이 읽은 것' 옆 창 값 — 서버가 준 값만 쓴다. 손님 이름 · 전화 · 주소 · 금액은 서버가 주지 않고, 여기서도 만들지 않는다.
 * - 도구 시간은 서버가 ms(정수)로 준다 → '0.5초'.
 * 답 판정(근거 칩 · 확신 줄 · 피드백 본문)은 answer-view.ts 가 맡는다.
 */

import type { Answer, ErpRead, Gaps, History, HistoryRow } from './types';

const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

/** 방문 갈래 → 상태 꼬리표 색(디자인 시스템 주문 상태 여덟 갈래 — 무채색 없음). */
const VISIT_ST: Record<string, string> = { measurement: 'contract', construction: 'site', as_visit: 'hold', shipping: 'make' };

const CERTAINTY: Record<string, { text: string; tone: string }> = {
  high: { text: '높음', tone: 'success' }, medium: { text: '보통', tone: 'warning' }, low: { text: '낮음', tone: 'danger' } };

const TONES = ['primary', 'success', 'warning', 'danger'];

function text(value: unknown): string {
  return value === null || value === undefined ? '' : String(value);
}

function pad(n: number): string {
  return (n < 10 ? '0' : '') + n;
}

/** 'YYYY-MM-DD' → '11-20 (금)'(요일은 그 날 그대로 — 시간대 없이 센다). 꼴이 틀리면 받은 글 그대로. */
export function dayLabel(iso: unknown): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(text(iso));
  if (!m) return text(iso);
  const day = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return m[2] + '-' + m[3] + ' (' + WEEKDAYS[day.getUTCDay()] + ')';
}

/** ms(정수) → '0.5초'. 0.1초가 안 되면 '0.1초 아래'. 수가 아니면 빈 글. */
export function secsLabel(ms: unknown): string {
  const n = Number(ms);
  if (ms === null || ms === undefined || ms === '' || !isFinite(n) || n < 0) return '';
  if (n < 100) return '0.1초 미만';
  return (Math.round(n / 100) / 10).toFixed(1) + '초';
}

/** 물은 때(ISO 'YYYY-MM-DDTHH:MM' — 한국 시각) → 오늘이면 '10:42', 아니면 '11-12'. */
export function whenLabel(iso: unknown, isToday: boolean): string {
  const m = /^\d{4}-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(text(iso));
  if (!m) return '';
  return isToday ? m[3] + ':' + m[4] : m[1] + '-' + m[2];
}

export interface HistoryItem {
  id: number | undefined;
  text: string;
  sub: string;
  icon: string;
  when: string;
}

/** 내 질문 한 줄 → {id, text, sub, icon, when}. 모름 · ERP 읽음 · 회사 지식 갈래(확신 · 물을 곳은 서버 글 그대로). */
export function historyItem(row: HistoryRow | null | undefined, isToday?: boolean): HistoryItem {
  const r: Partial<HistoryRow> = row || {};
  let sub: string[];
  let icon: string;
  if (r.unknown) {
    sub = ['모름', text(r.ask_label)];
    icon = 'help';
  } else if (r.erp) {
    sub = ['주문 조회', text(r.certainty_label)];
    icon = 'data-lineage';
  } else {
    sub = ['회사 지식', text(r.certainty_label)];
    icon = 'properties';
  }
  return { id: r.id, text: text(r.text), sub: sub.filter(Boolean).join(' · '), icon: icon,
           when: whenLabel(r.asked_at, !!isToday) };
}

/** 목록 전체 → {today: [줄], week: [줄], count, empty}. */
export function historyLists(data: History | null): { today: HistoryItem[]; week: HistoryItem[]; count: number; empty: boolean } {
  const d: History = data || {};
  const today = (d.today || []).map(function (row) { return historyItem(row, true); });
  const week = (d.week || []).map(function (row) { return historyItem(row, false); });
  return { today: today, week: week, count: today.length, empty: !today.length && !week.length };
}

export interface KindTag {
  text: string;
  tone: string;
  minimal: boolean;
  icon: string;
}

/** 답 머리 꼬리표 — 모름(주황 · 꽉 참) · ERP 읽기(파랑 · 옅음) · 그 밖 null. */
export function kindTag(data: Partial<Answer> | null): KindTag | null {
  const d: Partial<Answer> = data || {};
  if (d.unknown) return { text: '모름', tone: 'warning', minimal: false, icon: 'help' };
  if (d.kind === 'erp') return { text: '주문 조회', tone: 'primary', minimal: true, icon: 'data-lineage' };
  return null;
}

/** 답이 맞을 가능성 → 꼬리표 {text, tone}(모름이거나 값이 없으면 null — 높음 초록 · 보통 주황 · 낮음 빨강). */
export function certaintyTag(data: Partial<Answer> | null): { text: string; tone: string } | null {
  const d: Partial<Answer> = data || {};
  if (d.unknown || !d.certainty) return null;
  return CERTAINTY[d.certainty] || { text: text(d.certainty), tone: 'primary' };
}

/** 주문 · 방문 근거 칩(ERP 답만) — [{text, icon}]. */
export function erpChips(data: Partial<Answer> | null): { text: string; icon: string }[] {
  const d: Partial<Answer> = data || {};
  const erp = d.erp;
  if (d.unknown || d.kind !== 'erp' || !erp || !erp.order) return [];
  const chips = [{ text: '주문 #' + text(erp.order.id) + (erp.order.stage_label ? ' · ' + erp.order.stage_label : ''),
                   icon: 'cube' }];
  (erp.visits || []).forEach(function (v) {
    chips.push({ text: '방문 · ' + text(v.label) + ' ' + dayLabel(v.day) + (v.time_label ? ' ' + v.time_label : ''),
                 icon: 'calendar' });
  });
  return chips;
}

/** 물은 줄 — '김영업 · 10:42' + 가린 곳이 있으면 ' · N곳을 가려서 보냄'(서버가 센 수 — 글은 싣지 않는다 · 누구에게나). */
export function askedLine(me: unknown, clock: unknown, masked?: unknown): string {
  const parts = [text(me), text(clock)].filter(Boolean);
  const n = Number(masked) || 0;
  if (n > 0) parts.push('개인정보 ' + n + '곳 가림');
  return parts.join(' · ');
}

export interface ReadVisit {
  label: string;
  st: string;
  day: string;
  time: string;
  state: string;
}

export interface ReadTool {
  name: string;
  label: string;
  what: string;
  secs: string;
}

export interface ReadView {
  title: string;
  stage: { text: string; tone: string };
  products: string;
  manager: string;
  masked: string;
  visits: ReadVisit[];
  tools: ReadTool[];
  change: boolean;
}

/** '이 답이 읽은 것' 값 — erp 칸이 없거나 주문이 없으면 null(옆 창을 그리지 않는다). */
export function readView(erp: ErpRead | null | undefined): ReadView | null {
  if (!erp || !erp.order) return null;
  const order = erp.order;
  const tone = TONES.indexOf(order.stage_tone!) >= 0 ? order.stage_tone! : 'primary';
  return {
    title: '#' + text(order.id),
    stage: { text: text(order.stage_label || order.stage), tone: tone },
    products: (order.products || []).map(text).filter(Boolean).join(' · '),
    manager: text(order.manager_label),
    masked: (order.masked || []).map(text).filter(Boolean).join(' · '),
    visits: (erp.visits || []).map(function (v) {
      return { label: text(v.label), st: VISIT_ST[v.kind] || 'talk', day: dayLabel(v.day), time: text(v.time_label),
               state: text(v.state_label || v.state) };
    }),
    tools: (erp.tools || []).map(function (t) {
      return { name: text(t.name), label: text(t.label), what: text(t.what), secs: secsLabel(t.ms) };
    }),
    change: !!erp.change_asked
  };
}

/** 빈 지식 수 · 틀림 신고 수(관리 길잡이) — 빈 지식 목록(gaps.layers)에서 센다. */
export function gapCounts(gaps: Gaps | null | undefined): { gaps: number; wrong: number } {
  const out = { gaps: 0, wrong: 0 };
  const layers = (gaps && gaps.layers) || {};
  Object.keys(layers).forEach(function (layer) {
    (layers[layer] || []).forEach(function (g) {
      out.gaps += 1;
      out.wrong += Number(g.wrong) || 0;
    });
  });
  return out;
}

/** 지금 시각 → 'HH:MM'. */
export function clockOf(date?: Date): string {
  const d = date || new Date();
  return pad(d.getHours()) + ':' + pad(d.getMinutes());
}
