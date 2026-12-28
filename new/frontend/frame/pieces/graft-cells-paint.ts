/** 빈 자리에 수와 AI 제안 칩을 채운다. 글은 `textContent` 로만 넣는다. */

import { isKnown, kept, loadBadge, loadProposals, type Proposal } from './graft-cells-data';

const INBOX = '/brain?tab=inbox';
export const SLOT_SEL = '[data-graft-badge], [data-graft-tile], [data-graft-slot]';
let scanTimer = 0;

export function all(selector: string, root?: ParentNode): HTMLElement[] {
  return Array.prototype.slice.call((root || document).querySelectorAll(selector)) as HTMLElement[];
}

const on = (cell: string | null): boolean => !!(kept.badge && kept.badge.on && kept.badge.on[cell as string]);

const countText = (count: number): string => (count > 99 ? '99+' : String(count));

function setText(node: Element | null, text: string): void {
  if (node && node.textContent !== text) node.textContent = text;
}

/** 아이콘은 켠 사람에게만 보이고 수는 0 보다 클 때만 보인다. 폰 칸은 제안이 없으면 칸째 숨긴다. */
function paintBadges(): void {
  const badge = kept.badge;
  if (!badge) return;
  const total = Math.max(0, Number(badge.total) || 0);
  const actions = Math.max(0, Number(badge.actions) || 0);
  all('[data-graft-badge]').forEach((node) => {
    node.hidden = !on(node.getAttribute('data-graft-badge'));
    const count = node.querySelector<HTMLElement>('[data-graft-count]');
    if (count) {
      setText(count, countText(total));
      count.hidden = total < 1;
    }
    const link = node.matches('a') ? node : node.querySelector('a');
    if (link) link.setAttribute('aria-label', `회사 지식 승인 대기 ${total}`);
  });
  all('[data-graft-tile]').forEach((node) => {
    node.hidden = !on('mobile') || actions < 1;
    setText(node.querySelector('[data-graft-count]'), countText(actions));
    setText(node.querySelector('[data-graft-labels]'), (badge.labels || []).join(' · '));
  });
}

/** 말줄임은 글 칸에만 건다. 넓힌 누르는 자리가 잘리지 않게 하려는 것이다. */
function chipText(cell: string, name: string): HTMLElement {
  const text = document.createElement('span');
  text.className = 'foms-graft-chip__text';
  if (cell === 'pc') {
    const head = document.createElement('span');
    head.className = 'foms-graft-chip__head';
    head.textContent = 'AI 제안 · ';
    text.appendChild(head);
    text.appendChild(document.createTextNode(name));
  } else {
    // 태블릿 표는 칸이 좁아 '제안' 만 적는다.
    text.textContent = cell === 'tablet' ? '제안' : name;
  }
  return text;
}

function fillChip(node: HTMLElement, cell: string, item: Proposal): void {
  node.textContent = '';
  const mark = document.createElement('i');
  mark.className = 'fas fa-robot foms-graft-chip__icon';
  mark.setAttribute('aria-hidden', 'true');
  node.appendChild(mark);
  // PC 는 넣을 값이 있으면 값을, 그 밖에는 할 일 이름을 보인다. 다 못 보이는 글은 aria-label 과 title 에 온전히 둔다.
  const name = (cell === 'pc' && item.value_label) || item.label || '';
  const full = `AI 제안 · ${name}`;
  node.appendChild(chipText(cell, name));
  node.setAttribute('href', `${INBOX}&proposal=${encodeURIComponent(item.id)}`);
  node.setAttribute('aria-label', full);
  node.setAttribute('title', `${full} — ${item.agent_label || 'AI'} · 누르면 승인 대기`);
  node.setAttribute('data-foms-erp-no-shell', '');
  node.setAttribute('data-gnav-ignore', '1');
  node.hidden = false;
}

const cellOf = (node: Element): string => node.getAttribute('data-graft-cell') || 'pc';

/** 그 칸을 껐거나 아직 답이 없으면 그대로 둔다. */
function paintSlot(node: HTMLElement): void {
  const cell = cellOf(node);
  if (!on(cell)) return;
  const id = node.getAttribute('data-graft-slot') as string;
  if (!isKnown(id)) return;
  node.setAttribute('data-graft-done', '1');
  const item = kept.known[id];
  if (!item) {
    node.hidden = true;
    return;
  }
  fillChip(node, cell, item);
}

const waiting = (): HTMLElement[] => all('[data-graft-slot]').filter((node) => !node.hasAttribute('data-graft-done'));

async function fillSlots(): Promise<void> {
  const ids = waiting()
    .filter((node) => on(cellOf(node)) && /^\d+$/.test(node.getAttribute('data-graft-slot') || ''))
    .map((node) => node.getAttribute('data-graft-slot') as string);
  await loadProposals(ids);
  waiting().forEach(paintSlot);
}

export async function scan(): Promise<void> {
  // 자리가 없는 화면이면 묻지도 않는다.
  if (!document.querySelector(SLOT_SEL)) return;
  await loadBadge();
  paintBadges();
  if (on('pc') || on('tablet') || on('mobile')) await fillSlots();
}

export function scanSoon(): void {
  if (scanTimer) return;
  scanTimer = window.setTimeout(() => {
    scanTimer = 0;
    scan();
  }, 150);
}
