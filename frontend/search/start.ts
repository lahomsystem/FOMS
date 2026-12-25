/** 검색 창에서 누르고 치는 것을 받는다. */
import { getDialog, getInput, getResultsRoot } from './elements';
import {
  activeIndex,
  clearSearchResults,
  closeDialog,
  highlightIndex,
  navigateToHistorySearch,
  navigateToResult,
  onInput,
  openDialog,
  resultLinks,
  setActiveTab,
  takeOverEarlyOpen,
} from './overlay';
import { renderRecent } from './recent';

function onClick(event: MouseEvent & { target: Element }) {
  if (event.target.closest('[data-foms-search-open]')) {
    event.preventDefault();
    openDialog();
    return;
  }

  const dialog = getDialog();
  if (!dialog) {
    return;
  }

  if (event.target.closest('[data-foms-search-close]') && dialog.contains(event.target.closest('[data-foms-search-close]'))) {
    event.preventDefault();
    closeDialog();
    return;
  }

  if (event.target.closest('[data-foms-search-clear]') && dialog.contains(event.target.closest('[data-foms-search-clear]'))) {
    event.preventDefault();
    const input = getInput();
    if (input) {
      input.value = '';
      input.focus();
    }
    clearSearchResults();
    return;
  }

  const tab = event.target.closest('.foms-search-overlay__tab');
  if (tab && dialog.contains(tab)) {
    event.preventDefault();
    setActiveTab(tab.getAttribute('data-group') || 'all');
    return;
  }

  const recentBtn = event.target.closest('[data-foms-search-recent-term]');
  if (recentBtn && dialog.contains(recentBtn)) {
    event.preventDefault();
    const term = recentBtn.getAttribute('data-foms-search-recent-term') || '';
    const recentInput = getInput();
    if (recentInput && term) {
      recentInput.value = term;
      navigateToHistorySearch(recentInput);
    }
    return;
  }

  const historyLink = event.target.closest('[data-search-history-fallback]');
  if (historyLink && dialog.contains(historyLink)) {
    event.preventDefault();
    navigateToHistorySearch(getInput());
    return;
  }

  const resultTarget = event.target.closest('[data-search-result]');
  if (resultTarget && dialog.contains(resultTarget)) {
    event.preventDefault();
    navigateToResult(resultTarget);
  }
}

function onSearch(event: Event & { target: HTMLInputElement }) {
  if (!event.target || event.target.id !== 'foms-search-input') {
    return;
  }
  if (event.target.value.trim()) {
    event.preventDefault();
    navigateToHistorySearch(event.target);
  }
}

function onKeydown(event: KeyboardEvent & { target: Element }) {
  if (!event.target || event.target.id !== 'foms-search-input') {
    return;
  }
  const input = getInput();
  if (!input) {
    return;
  }
  const links = resultLinks();
  if (event.key === 'Enter' && (event.isComposing || event.keyCode === 229)) {
    return;
  }
  if (event.key === 'Enter' && activeIndex < 0 && input.value.trim()) {
    event.preventDefault();
    navigateToHistorySearch(input);
    return;
  }
  if (!links.length) {
    return;
  }
  if (event.key === 'ArrowDown') {
    event.preventDefault();
    highlightIndex(Math.min(activeIndex + 1, links.length - 1));
  } else if (event.key === 'ArrowUp') {
    event.preventDefault();
    highlightIndex(Math.max(activeIndex - 1, 0));
  } else if (event.key === 'Enter' && activeIndex >= 0 && links[activeIndex]) {
    event.preventDefault();
    navigateToResult(links[activeIndex]);
  }
}

function onSwap(event: CustomEvent<{ target?: Element }>) {
  const resultsRoot = getResultsRoot();
  if (event.detail && event.detail.target === resultsRoot) {
    highlightIndex(-1);
  }
}

/** 문서에 거는 것이라 한 번이면 된다. 옛 스크립트가 이미 듣고 있는 탭에서는 그쪽에 맡긴다. */
function listen(): void {
  const page = document.documentElement;
  if (!getDialog() || page.dataset.searchOverlay || '__FOMS_SEARCH_OVERLAY_BOUND' in window) return;
  page.dataset.searchOverlay = 'listening';
  document.addEventListener('click', onClick as EventListener);
  document.addEventListener('input', onInput as EventListener);
  document.addEventListener('search', onSearch as EventListener);
  document.addEventListener('keydown', onKeydown as EventListener);
  document.body.addEventListener('htmx:afterSwap', onSwap as EventListener);
  renderRecent();
  takeOverEarlyOpen();
}

listen();
