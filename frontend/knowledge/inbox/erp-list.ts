/** 승인 대기 AI 업무 제안의 목록 그리기 — PC 카드 · 왼쪽 AI 직원 수 · 폰 카드. */

import { clear, el } from '../shell/dom';
import { pcCard, phoneCard, phoneOk } from './erp-card';
import { paintAgentNav } from './erp-nav';
import type { ErpCard, ErpCtx, ErpHost, ErpList } from './erp-types';

const FIRST = 3;
const AGENT_ORDER = ['cs', 'schedule', 'ops'];

export interface ErpParts {
  status: HTMLElement;
  cards: HTMLElement;
  count: HTMLElement;
  moreRow: HTMLElement;
  rest: HTMLElement;
  moreText: HTMLElement;
}

export interface ErpState {
  data: ErpList | null;
  expanded: boolean;
  agent: string;
}

/** 바탕이 '나중에 볼 것'을 열었나(뿌리 data-ds-inbox-bin). */
export function later(): boolean {
  const r = document.querySelector('[data-ds-inbox]');
  return !!r && r.getAttribute('data-ds-inbox-bin') === 'later';
}

export function awake(state: ErpState, snoozed?: boolean): ErpCard[] {
  return ((state.data && state.data.cards) || []).filter(function (c) { return !c.snoozed === !snoozed; });
}

function restLine(shown: ErpCard[], all: ErpCard[]): string {
  const left: Record<string, number> = {};
  all.slice(shown.length).forEach(function (c) { left[c.agent] = (left[c.agent] || 0) + 1; });
  const names: Record<string, string | undefined> = {};
  all.forEach(function (c) { names[c.agent] = c.agent_label; });
  const bits = AGENT_ORDER.filter(function (k) { return left[k]; }).map(function (k) { return names[k] + ' ' + left[k] + '건'; });
  return all.length + '건 중 ' + shown.length + '건을 보고 있습니다. 남은 제안: ' + bits.join(', ');
}

export function renderPc(state: ErpState, parts: ErpParts, all: ErpCard[], ctx: () => ErpCtx): void {
  const list = state.agent ? all.filter(function (c) { return c.agent === state.agent; }) : all;
  const shown = state.expanded ? list : list.slice(0, FIRST);
  clear(parts.cards);
  const none = later() ? '보류한 AI 업무 제안이 없습니다.' : '처리할 AI 업무 제안이 없습니다.';
  if (!list.length) parts.cards.appendChild(el('li', { cls: 'f-small f-muted fb-erp-empty', text: none }));
  shown.forEach(function (c) { parts.cards.appendChild(pcCard(c, ctx())); });
  parts.moreRow.hidden = shown.length >= list.length;
  parts.rest.textContent = parts.moreRow.hidden ? '' : restLine(shown, list);
  parts.moreText.textContent = (list.length - shown.length) + '건 더 보기';
  parts.count.textContent = String(list.length);
}

function renderNav(state: ErpState): void {
  const by = (state.data && state.data.counts && state.data.counts.by_agent) || {};
  paintAgentNav(by, function (item, key) {
    item.classList.toggle('is-selected', state.agent === key);
    if (state.agent === key) item.setAttribute('aria-current', 'page'); else item.removeAttribute('aria-current');
  });
  const all = document.querySelector('[data-ds-nav="inbox"]');
  if (all && state.agent) { all.classList.remove('is-selected'); all.removeAttribute('aria-current'); }
}

/** 폰 카드 — 폰에서 승인할 수 있으면 폰 목록, 없으면 'PC 에서 볼 것' 목록의 맨 앞(바탕은 제 카드만 지우고 다시 넣는다). */
function renderPhone(all: ErpCard[], ctx: () => ErpCtx): void {
  const list = document.querySelector('[data-ds-phone-list]');
  if (!list) return;
  const pc = document.querySelector('[data-ds-phone-pc-list]') || list;
  [list, pc].forEach(function (box) {
    box.querySelectorAll('[data-ds-inbox-erp-card]').forEach(function (n) { box.removeChild(n); });
  });
  const anchors = { phone: list.firstChild, pc: pc.firstChild };
  all.forEach(function (c) {
    const ok = phoneOk(c);
    (ok ? list : pc).insertBefore(phoneCard(c, ctx()), ok ? anchors.phone : anchors.pc);
  });
}

export function render(state: ErpState, parts: ErpParts, host: ErpHost, ctx: () => ErpCtx): void {
  const all = awake(state);
  renderPc(state, parts, awake(state, later()), ctx);
  renderNav(state);
  renderPhone(all, ctx);
  host.setCount('actions', (state.data && state.data.counts && state.data.counts.total) || all.length);
  host.setCount('snoozed', awake(state, true).length);
}
