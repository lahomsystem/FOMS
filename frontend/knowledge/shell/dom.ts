/** 회사 지식 화면이 함께 쓰는 요소 만들기 · 자료 받기 · 보내기. */

import type { Display, Item } from '../lib/types';
import { badges, itemHref, stateClasses, typeInfo } from './view';

type Attribute = string | number | boolean | null | undefined;

export interface ElementOptions {
  cls?: string;
  text?: string | number | null;
  /** 값이 없거나 false 인 속성은 붙이지 않는다. */
  attrs?: Record<string, Attribute>;
  children?: readonly (Node | null | undefined | false)[];
}

/** 서버의 답. 거절당했어도 서버가 함께 준 자료(오류 코드 · 지금 버전 따위)는 `data` 에 남긴다. 연결이 끊겼으면 `status` 가 0 이다. */
export type Reply<T, Refused = Record<string, unknown>> =
  | { ok: true; status: number; data: T; error: null }
  | { ok: false; status: number; data: Refused | null; error: string };

interface Payload {
  success?: boolean;
  data?: unknown;
  error?: string;
}

/** 요소 하나 — opts: {cls, text, attrs, children}. 글은 textContent 로만. */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, opts?: ElementOptions): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  const o: ElementOptions = opts || {};
  if (o.cls) node.className = o.cls;
  if (o.text !== undefined && o.text !== null) node.textContent = String(o.text);
  Object.keys(o.attrs || {}).forEach(function (name) {
    const value = o.attrs![name];
    if (value !== undefined && value !== null && value !== false) node.setAttribute(name, String(value));
  });
  (o.children || []).forEach(function (child) { if (child) node.appendChild(child); });
  return node;
}

/** 아이콘(장식 — 화면 읽기에서 숨김). */
export function icon(name: string): HTMLElement {
  return el('i', { cls: 'fas ' + name + ' brain-chip__icon', attrs: { 'aria-hidden': 'true' } });
}

/** 유형 칩 — 색은 .brain-type--<유형> 클래스(인라인 스타일 없음). href 가 있으면 링크. */
export function typeChip(display: Display, type: string, href?: string): HTMLElement {
  const info = typeInfo(display, type);
  const chip = el(href ? 'a' : 'span', { cls: 'brain-chip brain-type--' + type, attrs: { href: href || null } });
  chip.appendChild(icon(info.icon));
  chip.appendChild(document.createTextNode(info.label));
  return chip;
}

/** 작은 표들(상태 · 확신 · 낡음 · 확인 필요). */
function badgeNodes(item: Item, display: Display): HTMLElement[] {
  return badges(item, display).map(function (b) { return el('span', { cls: 'brain-badge ' + b.cls, text: b.text }); });
}

/** 항목 줄(찾기 결과 · 링크 끝) — 유형 색 왼쪽 띠 · 상태 모양 · 이름 링크 · 표 · 글 앞부분. */
export function itemRow(ctx: { display: Display; itemBase: string }, item: Item, opts?: { tag?: 'li' | 'div'; chip?: boolean }): HTMLElement {
  const classes = ['brain-item', 'brain-type--' + item.type].concat(stateClasses(item));
  const row = el((opts && opts.tag) || 'li', { cls: classes.join(' ') });
  if (opts && opts.chip) row.appendChild(typeChip(ctx.display, item.type));
  row.appendChild(el('a', { cls: 'brain-item__name', text: item.name, attrs: { href: itemHref(ctx.itemBase, item.key) } }));
  badgeNodes(item, ctx.display).forEach(function (b) { row.appendChild(b); });
  if (item.snippet) row.appendChild(el('p', { cls: 'brain-item__snippet', text: item.snippet }));
  return row;
}

/** 알림 줄 글 — kind 'error' 면 빨강. */
export function setStatus(node: Element | null, text: string | null, kind?: string): void {
  if (!node) return;
  node.textContent = text || '';
  node.classList.toggle('is-error', kind === 'error');
}

/** 자식 모두 지우기. */
export function clear(node: Node | null): void {
  while (node && node.firstChild) node.removeChild(node.firstChild);
}

/** JSON 요청 — {ok, status, data, error}. 실패 답의 data(오류 코드 · 지금 판 같은 것)도 돌려준다.
 *  네트워크 · 꼴 오류는 정한 글로(서버 글은 정한 글만 온다). */
async function requestJson<T, Refused>(url: string, init: RequestInit): Promise<Reply<T, Refused>> {
  try {
    const response = await fetch(url, Object.assign({ credentials: 'same-origin' }, init || {}));
    let payload: Payload | null = null;
    try {
      payload = await response.json() as Payload | null;
    } catch (parseError) {
      return { ok: false, status: response.status, data: null, error: '응답을 읽지 못했습니다(' + response.status + ').' };
    }
    if (!payload || payload.success !== true) {
      return { ok: false, status: response.status, data: ((payload && payload.data) || null) as Refused | null,
               error: (payload && payload.error) || '처리하지 못했습니다.' };
    }
    return { ok: true, status: response.status, data: payload.data as T, error: null };
  } catch (networkError) {
    return { ok: false, status: 0, data: null, error: '연결이 끊겼습니다. 잠시 후 다시 시도해 주세요.' };
  }
}

/** GET 으로 JSON 을 받는다. */
export function getJson<T, Refused = Record<string, unknown>>(url: string): Promise<Reply<T, Refused>> {
  return requestJson(url, { headers: { Accept: 'application/json' } });
}

/** POST JSON(본문 객체). */
export function postJson<T, Refused = Record<string, unknown>>(url: string, body: object): Promise<Reply<T, Refused>> {
  return requestJson(url, { method: 'POST', body: JSON.stringify(body || {}),
                            headers: { Accept: 'application/json', 'Content-Type': 'application/json' } });
}

/** data-* JSON 읽기(틀리면 fallback). */
export function safeJsonParse<T>(value: string | null | undefined, fallback: T): T {
  try {
    const text = String(value || '').trim();
    return text ? JSON.parse(text) as T : fallback;
  } catch (error) {
    return fallback;
  }
}
