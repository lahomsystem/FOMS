/** 자료를 화면에 보일 글 · 색 · 주소로 바꾼다. DOM 은 만지지 않는다. */

import type { Display, Item, LinkInfo, TypeInfo } from '../lib/types';

const FALLBACK_COLOR = '#475569';

/** 유형 → {label, color, icon}. 모르는 유형은 키 그대로 · 회청색. */
export function typeInfo(display: Display | null, type: string): TypeInfo {
  const t = display && display.types && display.types[type];
  return t ? { label: t.label, color: t.color, icon: t.icon } : { label: String(type || ''), color: FALLBACK_COLOR, icon: 'fa-circle' };
}

/** 링크 종류 → {label, color, out, in}. */
export function linkInfo(display: Display | null, kind: string): LinkInfo {
  const l = display && display.links && display.links[kind];
  return l ? l : { label: String(kind || ''), color: FALLBACK_COLOR, out: String(kind || ''), in: String(kind || '') };
}

/** 상태 모양 클래스 — 초안 점선 · 은퇴 회색 · 낡음 주황 테두리(겹칠 수 있다). */
export function stateClasses(item: Pick<Item, 'status' | 'stale'> | null): string[] {
  const out: string[] = [];
  if (item && item.status === 'draft') out.push('brain-state--draft');
  if (item && item.status === 'retired') out.push('brain-state--retired');
  if (item && item.stale) out.push('brain-state--stale');
  return out;
}

function nameIn(display: Display, group: 'statuses' | 'confidences', code: string): string {
  return display?.[group]?.[code] || code;
}

interface Badge {
  text: string;
  cls: string;
}

/** 줄 옆 작은 표 — 상태(반영 아니면) · 확신 · 낡음 · 확인 필요. [{text, cls}] */
export function badges(item: Item, display: Display): Badge[] {
  const out: Badge[] = [];
  if (item.status && item.status !== 'active') {
    out.push({ text: nameIn(display, 'statuses', item.status), cls: 'brain-badge--' + item.status });
  }
  if (item.confidence) {
    out.push({ text: nameIn(display, 'confidences', item.confidence), cls: 'brain-badge--' + item.confidence });
  }
  if (item.stale) out.push({ text: '확인일 지남', cls: 'brain-badge--stale' });
  if (item.needs_check) out.push({ text: '확인 필요', cls: 'brain-badge--check' });
  return out;
}

const TABLE_KEYS = ['type', 'layer', 'brand', 'status', 'grade', 'confidence', 'check', 'sort'];

/** 지식 표 물음 글(정한 차례 · 빈 값 빼고 · 쪽은 2 이상만). */
export function tableParams(state: Record<string, string | number>): string {
  const parts: string[] = [];
  TABLE_KEYS.forEach(function (key) {
    const value = state && state[key];
    if (value) parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(String(value)));
  });
  if (state && Number(state.page) > 1) parts.push('page=' + Math.floor(Number(state.page)));
  return parts.join('&');
}

/** 쪽 안내 — {hasPrev, hasNext, text}. */
export function pager(page: number, pages: number, total: number, perPage: number): { hasPrev: boolean; hasNext: boolean; text: string } {
  const p = Math.max(1, Number(page) || 1);
  const last = Math.max(1, Number(pages) || 1);
  const size = Math.max(1, Number(perPage) || 1);
  const count = Math.max(0, Number(total) || 0);
  const from = count ? (p - 1) * size + 1 : 0;
  const to = Math.min(count, p * size);
  return { hasPrev: p > 1, hasNext: p < last,
           text: count ? (from + '–' + to + ' / 전체 ' + count + '개 (' + p + '/' + last + '페이지)') : '0개' };
}

/** 항목 카드 주소 — 키의 '/' 마디는 그대로, 마디 안 글자는 이스케이프. */
export function itemHref(base: string, key: string): string {
  return String(base || '') + String(key || '').split('/').map(encodeURIComponent).join('/');
}

/** 판 한 층의 동작 수 → '새로 만듦 3 · 고침 1'. */
export function countsText(counts: Record<string, number>, display: Display): string {
  const ops = (display && display.ops) || {};
  return Object.keys(counts || {}).sort().map(function (op) {
    return (ops[op] || op) + ' ' + counts[op];
  }).join(' · ');
}
