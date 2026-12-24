/**
 * 정산 화면의 탭. 지금 열린 탭은 화면 뿌리의 `data-settlement-active-tab` 이 정본이다.
 * CSS 와 다른 탭의 스크립트가 그 속성을 지켜본다.
 */

import { closestTo, findAll } from '../lib/dom';

export const DEFAULT_TAB = 'summary';
const ACTIVE_TAB = 'data-settlement-active-tab';
const TAB_SELECTOR = '[data-settlement-tab]';

function tabKeyOf(tab: Element | undefined): string {
  return tab?.getAttribute('data-settlement-tab') ?? '';
}

export function activeTab(root: HTMLElement): string {
  return root.getAttribute(ACTIVE_TAB) ?? DEFAULT_TAB;
}

/** 탭 하나를 열고 나머지를 감춘다. 모르는 이름이면 요약 탭을 연다. */
export function openTab(root: HTMLElement, wanted: string, moveFocus = false): void {
  const tabs = findAll<HTMLButtonElement>(root, TAB_SELECTOR);
  if (!tabs.length) return;
  const key = tabs.some((tab) => tabKeyOf(tab) === wanted) ? wanted : DEFAULT_TAB;
  root.setAttribute(ACTIVE_TAB, key);
  for (const tab of tabs) {
    const selected = tabKeyOf(tab) === key;
    tab.setAttribute('aria-selected', String(selected));
    tab.tabIndex = selected ? 0 : -1;
    if (selected && moveFocus) tab.focus();
  }
  for (const pane of findAll(root, '[data-settlement-pane]')) {
    pane.hidden = pane.getAttribute('data-settlement-pane') !== key;
  }
}

/** 화살표 · Home · End 가 가리키는 탭의 차례. 다른 글쇠면 null 이다. */
function targetIndex(key: string, index: number, count: number): number | null {
  if (key === 'ArrowLeft') return (index - 1 + count) % count;
  if (key === 'ArrowRight') return (index + 1) % count;
  if (key === 'Home') return 0;
  if (key === 'End') return count - 1;
  return null;
}

/** 탭 단추와 키보드를 잇는다. 탭을 바꿀 때마다 `onOpen` 을 부른다. */
export function setUpTabs(root: HTMLElement, onOpen: () => void): void {
  root.addEventListener('click', (event) => {
    const tab = closestTo(event, TAB_SELECTOR);
    if (!tab) return;
    openTab(root, tabKeyOf(tab));
    onOpen();
  });
  root.addEventListener('keydown', (event) => {
    const tab = closestTo(event, TAB_SELECTOR);
    if (!tab) return;
    const tabs = findAll(root, TAB_SELECTOR);
    const next = targetIndex(event.key, tabs.indexOf(tab), tabs.length);
    if (next === null) return;
    event.preventDefault();
    openTab(root, tabKeyOf(tabs[next]), true);
    onOpen();
  });
}
