/** 검색 창을 여닫고, 고른 결과나 전체 결과 화면으로 옮겨 간다. */
import { getDialog, getGroupInput, getInput, getResultsRoot, getResultsWrap } from './elements';
import { pushRecent, renderRecent } from './recent';

interface ErpShell {
  isShellFragmentSwapUrl?: (href: string) => boolean;
  beginShellNavigationPending?: () => void;
  navigateByShell?: (path: string, options: { bypassCache: boolean }) => void;
}

declare global {
  interface Window {
    FOMS_ERP_SHELL?: ErpShell;
  }
}

export let activeIndex = -1;
let historyNavigationStarted = false;

export function setResultsVisible(show: boolean) {
  const resultsWrap = getResultsWrap();
  if (resultsWrap) {
    resultsWrap.hidden = !show;
  }
}

export function openDialog() {
  const dialog = getDialog();
  if (!dialog) {
    return;
  }
  if (typeof dialog.showModal === 'function') {
    dialog.showModal();
  } else {
    dialog.setAttribute('open', 'open');
  }
  renderRecent();
  clearSearchResults();
  historyNavigationStarted = false;
  const input = getInput();
  if (input) {
    input.value = '';
    window.setTimeout(function () { input.focus(); }, 0);
  }
  // 어느 화면·탭에서 열든 전체 기준으로 시작한다. 지난번 범주 탭(고객/주문/도면)이
  // 남아 있으면 같은 검색어라도 결과가 좁아진다.
  setActiveTab('all');
}

// 셸 첫 누름 스크립트(erp_mobile_early_tap.html)가 이 파일이 묶이기 전에 창을 먼저 열었으면(data-foms-early-open)
// 여는 나머지 준비만 한다. 그사이 친 글은 지우지 않는다. 찾는 칸에 알리기는 하지만 htmx 가 아직 칸을 묶기 전이라
// 바로 찾지는 못하고, 글자를 더 쳐야 찾는다(옛 결함).
export function takeOverEarlyOpen() {
  const dialog = getDialog();
  if (!dialog || !dialog.hasAttribute('data-foms-early-open')) {
    return;
  }
  dialog.removeAttribute('data-foms-early-open');
  if (!dialog.open) {
    return;
  }
  historyNavigationStarted = false;
  const input = getInput();
  if (!input || !input.value.trim()) {
    clearSearchResults();
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { setActiveTab('all'); }, { once: true });
  } else {
    setActiveTab('all');
  }
}

export function closeDialog() {
  const dialog = getDialog();
  if (!dialog) {
    return;
  }
  if (typeof dialog.close === 'function') {
    dialog.close();
  } else {
    dialog.removeAttribute('open');
  }
  activeIndex = -1;
}

export function setActiveTab(group: string) {
  const dialog = getDialog();
  if (!dialog) {
    return;
  }
  dialog.querySelectorAll('.foms-search-overlay__tab').forEach(function (tab) {
    const isActive = tab.getAttribute('data-group') === group;
    tab.classList.toggle('is-active', isActive);
    tab.setAttribute('aria-selected', isActive ? 'true' : 'false');
  });
  const groupInput = getGroupInput();
  if (groupInput) {
    groupInput.value = group;
  }
  const input = getInput();
  if (input && input.value.trim()) {
    input.dispatchEvent(new Event('input', { bubbles: true }));
  }
}

export function resultLinks() {
  const resultsRoot = getResultsRoot();
  if (!resultsRoot) {
    return [];
  }
  return Array.prototype.slice.call(
    resultsRoot.querySelectorAll('[data-search-result]')
  );
}

export function clearSearchResults() {
  const resultsRoot = getResultsRoot();
  if (resultsRoot) {
    resultsRoot.innerHTML = '';
  }
  setResultsVisible(false);
  activeIndex = -1;
}

function buildHistorySearchHref(input: HTMLInputElement) {
  const base = input.getAttribute('data-search-history-url') || '/erp/history/';
  const url = new URL(base, window.location.origin);
  url.searchParams.set('q', input.value.trim());
  url.searchParams.set('from_search', '1');
  return url.pathname + url.search;
}

// 검색 키·최근 검색·"전체 결과 보기"는 모두 여기 한 곳으로 간다 — 범주 탭과 무관하게
// 전체 기준 결과 화면. 입구마다 결과가 달라 보이던 문제를 막는다.
export function navigateToHistorySearch(input: HTMLInputElement | null) {
  if (!input || historyNavigationStarted || !input.value.trim()) {
    return;
  }
  // 시공팀은 이력 화면이 없다 — 검색은 미리보기 목록에서 끝난다.
  if (input.getAttribute('data-search-no-history') === '1') {
    pushRecent(input.value);
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.blur();
    return;
  }
  historyNavigationStarted = true;
  const historyHref = buildHistorySearchHref(input);
  pushRecent(input.value);
  closeDialog();
  window.location.assign(historyHref);
}

/** 셸이 가운데만 갈아 끼울 수 있는 주소면 그렇게 옮기고 true. 못 하거나 하다가 오류가 나면 false 이고, 부른 쪽이 화면을 통째로 옮긴다. */
function moveInShell(href: string): boolean {
  const shell = window.FOMS_ERP_SHELL;
  try {
    const target = new URL(href, window.location.origin);
    if (target.origin !== window.location.origin || !shell?.isShellFragmentSwapUrl?.(target.href) || !shell.navigateByShell) {
      return false;
    }
    shell.beginShellNavigationPending?.();
    closeDialog();
    shell.navigateByShell(target.pathname + target.search + target.hash, { bypassCache: true });
    return true;
  } catch {
    return false;
  }
}

export function navigateToResult(link: Element) {
  const href = (link.getAttribute('href') || '').trim();
  if (!href || href === '#') {
    return;
  }
  const input = getInput();
  if (input) {
    pushRecent(input.value);
  }
  clearSearchResults();
  if (moveInShell(href)) {
    return;
  }
  closeDialog();
  window.location.assign(href);
}

export function highlightIndex(index: number) {
  const links = resultLinks();
  links.forEach(function (link, i) {
    link.classList.toggle('is-active', i === index);
  });
  activeIndex = index;
  if (index >= 0 && links[index]) {
    links[index].scrollIntoView({ block: 'nearest' });
  }
}

export function onInput(event: Event & { target: HTMLInputElement }) {
  if (!event.target || event.target.id !== 'foms-search-input') {
    return;
  }
  setResultsVisible(Boolean(event.target.value.trim()));
  activeIndex = -1;
}
