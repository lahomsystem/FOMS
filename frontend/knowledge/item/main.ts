/**
 * 지식 상세 화면([data-ds-item]) — 탭 · 되돌리기 목록 펼치기 · 쓰인 곳. 제안 단추 · 연결된 지식 탭 · 뇌 보기 탭도 여기서 켠다.
 *
 * - 탭: 패널을 보이고 숨긴 뒤 탭 단추에 'shown.bs.tab' · 'hidden.bs.tab' 을 쏜다. 그림을 그리는 쪽이 이 사건을 듣고 탭을 열 때만
 *   라이브러리를 받는다. 주소 끝 #neighbours · #brain3d · #history 면 그 탭으로 열고, 화살표 키로 탭을 옮긴다.
 * - 쓰인 곳: data-usage-url 이 있을 때만(서버가 정한다) 읽어 읽은 쪽마다 수 · 막대 · 최근 줄 · 연결된 ERP 항목을 그린다.
 */

import type { Display } from '../lib/types';
import { clear, el, getJson, safeJsonParse, setStatus } from '../shell/dom';
import { startBrain3d } from '../map3d/tab';
import { erpChip, num, shortDay, toneCls, usageBars } from '../search/view';
import { startActions } from './actions';
import { startNeighbours } from './neighbours';
import type { ItemErpLink, ItemUsage } from './types';

const HASH_TABS: Record<string, string> = { '#neighbours': 'neighbours', '#brain3d': 'brain3d', '#history': 'history' };
let root: HTMLElement;
let display: Display;
let current = 'main';

function tabButton(name: string): HTMLElement | null {
  return root.querySelector<HTMLElement>('[data-ds-item-tab="' + name + '"]');
}

function fire(button: HTMLElement | null, type: string): void {
  if (button) button.dispatchEvent(new CustomEvent(type, { bubbles: true }));
}

/** 탭 하나를 연다 — 숨긴 탭(뇌 보기를 못 그리는 기기)은 열지 않는다. */
function show(name: string, focus?: boolean): void {
  const button = tabButton(name);
  if (!button || button.hidden || name === current) return;
  const before = tabButton(current);
  root.querySelectorAll('[data-ds-item-tab]').forEach(function (tab) {
    const on = tab === button;
    tab.setAttribute('aria-selected', on ? 'true' : 'false');
    tab.setAttribute('tabindex', on ? '0' : '-1');
  });
  root.querySelectorAll<HTMLElement>('[data-ds-item-panel]').forEach(function (panel) {
    panel.hidden = panel.getAttribute('data-ds-item-panel') !== name;
  });
  current = name;
  if (focus) button.focus();
  fire(before, 'hidden.bs.tab');
  fire(button, 'shown.bs.tab');
}

function bars(usage: ItemUsage): HTMLElement {
  const grid = el('div', { cls: 'fb-usage' });
  usageBars(usage.by_reader).forEach(function (bar) {
    const col = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-usage-reader': bar.key } });
    col.appendChild(el('span', { cls: 'f-small f-muted', text: bar.label }));
    col.appendChild(el('span', { cls: 'f-h3 f-num', text: num(bar.n) }));
    col.appendChild(el('progress', { cls: 'fb-bar', attrs: { max: '100', value: String(bar.pct),
                                                                'aria-label': bar.label + ' ' + bar.n } }));
    grid.appendChild(col);
  });
  return grid;
}

function recent(usage: ItemUsage): HTMLElement {
  const list = el('ul', { cls: 'f-col f-gap4' });
  (usage.recent || []).forEach(function (row) {
    const li = el('li', { cls: 'fb-recent' });
    li.appendChild(el('span', { cls: 'f-small f-muted f-num', text: shortDay(row.day) }));
    li.appendChild(el('span', { cls: 'f-ai-mark', text: row.agent_label }));
    li.appendChild(el('span', { cls: 'f-small f-ellipsis', text: row.text || '—' }));
    li.appendChild(el('span', { cls: 'f-tag ' + toneCls(row.tone), text: row.state }));
    list.appendChild(li);
  });
  if (!(usage.recent || []).length) list.appendChild(el('li', { cls: 'f-small f-muted', text: '지난 2주 동안 사용한 기록이 없습니다.' }));
  return list;
}

/** ERP 물건 칩 글(판 ⑧ 꼴) — 적용 대상이면 '제품 라인 · 이름', 걸린 공정 단계면 이름만. */
function erpChipText(link: ItemErpLink): string {
  const label = String(link.label || '');
  if (link.rel === 'at_step') return label;
  const type = ((display.types || {}).product_line || {}).label || '';
  return type ? type + ' · ' + label : label;
}

function erpLinks(usage: ItemUsage): HTMLElement {
  const list = el('ul', { cls: 'f-col f-gap4' });
  const onto = root.getAttribute('data-onto-url') || '';
  (usage.erp_links || []).forEach(function (link) {
    const c = erpChip(link);
    const info = (display.links || {})[link.rel as string];
    const li = el('li', { cls: 'fb-erp-row' });
    li.appendChild(el('span', { cls: 'f-small f-muted fb-erp-rel', text: info ? info.out : String(link.rel || '') }));
    const href = onto && link.type ? onto + '&kind=erp&id=' + encodeURIComponent(String(link.type)) : null;
    const chip = el(href ? 'a' : 'span', { cls: 'f-chip fb-erp-chip', attrs: { href: href,
      title: (link.type_label ? '온톨로지에서 ' + link.type_label + ' 보기' : null) } });
    chip.appendChild(el('span', { cls: 'f-i i-' + c.icon, attrs: { 'aria-hidden': 'true' } }));
    chip.appendChild(el('span', { cls: 'f-ellipsis', text: erpChipText(link) }));
    li.appendChild(chip);
    if (c.note) li.appendChild(el('span', { cls: 'f-small f-muted fb-erp-note', text: c.note }));
    list.appendChild(li);
  });
  if (!(usage.erp_links || []).length) list.appendChild(el('li', { cls: 'f-small f-muted', text: '연결된 ERP 항목이 없습니다.' }));
  return list;
}

async function loadUsage(): Promise<void> {
  const url = root.getAttribute('data-usage-url');
  const body = root.querySelector('[data-ds-item-usage-body]');
  const status = root.querySelector('[data-ds-item-usage-status]');
  if (!url || !body) return;
  const res = await getJson<ItemUsage>(url);
  if (!res.ok || !res.data || !res.data.by_reader) {
    setStatus(status, res.ok ? '사용처를 불러오지 못했습니다.' : res.error, 'error');
    return;
  }
  clear(body);
  body.appendChild(bars(res.data));
  body.appendChild(recent(res.data));
  body.appendChild(el('hr', { cls: 'f-divider' }));
  body.appendChild(el('span', { cls: 'f-h6', text: '연결된 ERP 항목' }));
  body.appendChild(erpLinks(res.data));
}

/** 그림 위젯 스크립트(뒤에 실린다)가 듣개를 단 뒤에 주소 끝의 탭을 연다. */
function start(): void {
  const name = HASH_TABS[window.location.hash];
  if (name) show(name);
  loadUsage();
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const tab = target.closest('[data-ds-item-tab]');
  const opener = target.closest('[data-ds-item-open]');
  if (tab) show(tab.getAttribute('data-ds-item-tab') as string);
  else if (opener) show(opener.getAttribute('data-ds-item-open') as string, true);
}

function onArrow(event: KeyboardEvent): void {
  if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
  const tabs = Array.from(root.querySelectorAll<HTMLElement>('[data-ds-item-tab]')).filter(function (t) { return !t.hidden; });
  const at = tabs.indexOf(tabButton(current) as HTMLElement);
  const to = tabs[(at + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
  if (to) {
    event.preventDefault();
    show(to.getAttribute('data-ds-item-tab') as string, true);
  }
}

/** '옛 판으로 되돌리기 제안' 단추가 지난 버전 목록을 펼친다. */
function bindRollback(): void {
  const toggle = document.querySelector('[data-ds-item-rollback-toggle]');
  const olders = document.querySelector<HTMLElement>('[data-ds-item-rollback]');
  if (!toggle || !olders) return;
  toggle.addEventListener('click', function () {
    const open = olders.hidden;
    olders.hidden = !open;
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
}

export function startItem(page: HTMLElement): void {
  root = page;
  const card = document.querySelector('[data-brain-card]');
  display = safeJsonParse<Display>(card ? card.getAttribute('data-display') : '', {});
  current = 'main';
  root.addEventListener('click', onClick);
  root.querySelector<HTMLElement>('[data-ds-item-tabs]')!.addEventListener('keydown', onArrow);
  bindRollback();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else start();
}

// 거는 차례가 뜻이 있다: 탭(주소 끝의 탭 열기까지) → 제안 단추 → 연결된 지식 → 뇌 보기.
const page = document.querySelector<HTMLElement>('[data-ds-item]');
if (page) startItem(page);
const brainCard = document.querySelector<HTMLElement>('[data-brain-card]');
if (brainCard) startActions(brainCard);
const around = document.querySelector<HTMLElement>('[data-brain-nb]');
if (around && brainCard) startNeighbours(around, brainCard);
startBrain3d();
