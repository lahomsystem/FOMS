/**
 * 승인 대기 왼쪽 길잡이의 AI 직원별 수 — '다시 확인' · '판 · 기록' 보기용(세 보기가 같은 수).
 * 승인 대기 보기는 erp.ts 가 같은 일을 카드와 함께 한다.
 *
 * GET /api/erp-actions/inbox 한 번 → [data-erp-agent-count] 수(0 은 흐리게) · 바탕에 setCount('actions' · 'snoozed')
 * (위 줄 · '모두' · '나중에 볼 것' 수). 요청은 shell/dom.ts 한 곳(try/catch + data.success), 글은 textContent 만.
 */

import { getJson } from '../shell/dom';
import type { ErpCounts, ErpHost, ErpList } from './erp-types';

/** 왼쪽 AI 직원 줄마다 수를 적고 0 이면 흐리게 — each 는 줄마다 더 할 일. */
export function paintAgentNav(by: Record<string, number>, each?: (item: Element, key: string | null) => void): void {
  document.querySelectorAll('[data-erp-agent-nav]').forEach(function (item) {
    const key = item.getAttribute('data-erp-agent-nav');
    const n = item.querySelector('[data-erp-agent-count]');
    if (n) n.textContent = String(by[key!] || 0);
    item.classList.toggle('fb-nav-item--muted', !by[key!]);
    if (each) each(item, key);
  });
}

function paint(counts: ErpCounts, host: Pick<ErpHost, 'setCount'>): void {
  paintAgentNav(counts.by_agent || {});
  host.setCount('actions', counts.total || 0);
  host.setCount('snoozed', counts.snoozed || 0);
}

/** 바탕이 준비를 알리면(이미 알렸으면 바로) run 을 한 번만 부른다. */
export function whenInboxReady(root: Element, run: () => void): void {
  let started = false;

  function start() {
    if (started) return;
    started = true;
    run();
  }

  if (root.getAttribute('data-ds-inbox-ready') === '1') start();
  else {
    root.addEventListener('ds:inbox-ready', start, { once: true });
    document.addEventListener('DOMContentLoaded', start, { once: true });
  }
}

/** 가운데 칸이 없는 보기에서만 돈다(data-erp-nav-api 가 있고 data-erp-section 이 없을 때). root 는 [data-ds-inbox]. */
export function startErpNav(root: Element, host: Pick<ErpHost, 'setCount'>): void {
  const nav = document.querySelector('[data-erp-nav-api]');
  if (!nav || document.querySelector('[data-erp-section]')) return;
  whenInboxReady(root, async function () {
    const res = await getJson<ErpList>(nav.getAttribute('data-erp-nav-api') + '/inbox');
    if (res.ok && res.data) paint(res.data.counts || {}, host);
  });
}
