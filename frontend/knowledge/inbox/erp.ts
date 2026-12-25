/**
 * 승인 대기 'AI 할 일 제안' 칸을 켠다 — templates/knowledge/partials/inbox_erp_section.html.
 *
 * ?agent=<직원> 이면 그 직원 제안만. 접은 제안은 왼쪽 '나중에 볼 것'(바탕의 연 묶음 later — 수에도 든다)에서 다시 보인다.
 * 바탕이 'ds:inbox-ready' 를 알린 뒤에 시작한다. 글은 textContent 만.
 */

import { PHONE_QUERY } from '../shell/frame';
import { onAct } from './erp-act';
import { refresh } from './erp-form';
import { whenInboxReady } from './erp-nav';
import { ErpScreen } from './erp-screen';
import type { ErpHost } from './erp-types';

function onNav(screen: ErpScreen, link: Element, event: Event): void {
  event.preventDefault();
  const key = link.getAttribute('data-erp-agent-nav')!;
  screen.state.agent = screen.state.agent === key ? '' : key;
  screen.state.expanded = false;
  screen.render();
}

function onClick(screen: ErpScreen, event: Event): void {
  const t = event.target as Element | null;
  if (!t || !t.closest) return;
  const nav = t.closest('[data-erp-agent-nav]');
  if (nav && screen.state.data && !screen.host.isPhone()) { onNav(screen, nav, event); return; }
  if (t.closest('[data-ds-nav="inbox"]') && screen.state.agent) { screen.state.agent = ''; screen.render(); }
  const button = t.closest<HTMLButtonElement>('[data-erp-act]');
  if (button && !button.disabled && button.closest('[data-erp-section], [data-erp-aside], [data-ds-inbox-erp-card]')) onAct(screen, button);
}

function refreshForm(screen: ErpScreen, event: Event): void {
  const target = event.target as Element | null;
  const node = target && target.closest ? target.closest('[data-erp-aside]') : null;
  if (node && screen.state.detail) refresh(node, screen.state.detail);
}

function bind(screen: ErpScreen): void {
  const state = screen.state;
  document.addEventListener('click', function (event) { onClick(screen, event); });
  document.addEventListener('input', function (event) { refreshForm(screen, event); });
  document.addEventListener('change', function (event) { refreshForm(screen, event); });
  document.addEventListener('keydown', function (event) {  // Esc 는 바탕이 옆 창을 닫는다 — 고른 카드 표시만 지운다
    if (event.key === 'Escape' && state.detail) { state.detail = null; screen.renderPc(); }
  });
  window.matchMedia(PHONE_QUERY).addEventListener('change', function () { if (state.data) screen.render(); });
  document.addEventListener('ds:inbox-bin', function () { if (state.data) { state.expanded = false; screen.renderPc(); } });
}

/** root 는 [data-ds-inbox]. 문서에 [data-erp-section] 이 없으면(다른 보기 · 스위치 꺼짐) 아무것도 하지 않는다. */
export function startErp(root: Element, host: ErpHost): void {
  const section = document.querySelector('[data-erp-section]');
  if (!section) return;
  const screen = new ErpScreen(section, host);
  whenInboxReady(root, async function () {
    bind(screen);
    if (await screen.load() && screen.state.start) await screen.openDetail(screen.state.start);
  });
}
