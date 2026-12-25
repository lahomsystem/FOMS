/** 검색 창에서 누르고 치는 것을 받는다. */
import { ask, offer } from '../shell/hub';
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

const LISTENING = '__FOMS_SEARCH_OVERLAY_BOUND';

/** 창 맨 위의 지우기 단추. */
function clearTyped() {
  const input = getInput();
  if (input) {
    input.value = '';
    input.focus();
  }
  clearSearchResults();
}

function searchRecentTerm(chip: Element) {
  const term = chip.getAttribute('data-foms-search-recent-term') || '';
  const input = getInput();
  if (input && term) {
    input.value = term;
    navigateToHistorySearch(input);
  }
}

/** 창 안에서 누를 수 있는 것과 하는 일. 위에서부터 보고 맨 먼저 맞는 하나만 한다. */
const PRESSES: [selector: string, act: (pressed: Element) => void][] = [
  ['[data-foms-search-close]', closeDialog],
  ['[data-foms-search-clear]', clearTyped],
  ['.foms-search-overlay__tab', (tab) => setActiveTab(tab.getAttribute('data-group') || 'all')],
  ['[data-foms-search-recent-term]', searchRecentTerm],
  ['[data-search-history-fallback]', () => navigateToHistorySearch(getInput())],
  ['[data-search-result]', navigateToResult],
];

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
  for (const [selector, act] of PRESSES) {
    const pressed = event.target.closest(selector);
    if (pressed && dialog.contains(pressed)) {
      event.preventDefault();
      act(pressed);
      return;
    }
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

/** 화살표로 고른 결과가 있으면 그리로, 없으면 친 글의 전체 결과 화면으로 간다. */
function pressEnter(event: KeyboardEvent, input: HTMLInputElement) {
  if (activeIndex < 0 && input.value.trim()) {
    event.preventDefault();
    navigateToHistorySearch(input);
    return;
  }
  const picked = resultLinks()[activeIndex];
  if (picked) {
    event.preventDefault();
    navigateToResult(picked);
  }
}

function pressArrow(event: KeyboardEvent) {
  const links = resultLinks();
  if (!links.length) {
    return;
  }
  event.preventDefault();
  highlightIndex(event.key === 'ArrowDown' ? Math.min(activeIndex + 1, links.length - 1) : Math.max(activeIndex - 1, 0));
}

function onKeydown(event: KeyboardEvent & { target: Element }) {
  const input = getInput();
  if (!input || event.target?.id !== 'foms-search-input') {
    return;
  }
  // 한글을 조합하는 중의 Enter 는 글자를 마무리하는 것이다. 그 Enter 로 옮겨 가면 안 된다.
  if (event.key === 'Enter' && !event.isComposing && event.keyCode !== 229) {
    pressEnter(event, input);
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    pressArrow(event);
  }
}

function onSwap(event: CustomEvent<{ target?: Element }>) {
  const resultsRoot = getResultsRoot();
  if (event.detail && event.detail.target === resultsRoot) {
    highlightIndex(-1);
  }
}

/**
 * 문서에 거는 것이라 한 번이면 된다. 옛 스크립트가 이미 듣고 있는 탭에서는 그쪽에 맡긴다.
 * 옛 스크립트와 같은 이름을 내놓아야 첫 누름 스크립트(erp_mobile_early_tap.html)도 검색 창에서 손을 뗀다.
 */
function listen(): void {
  if (!getDialog() || ask(LISTENING)) return;
  offer(LISTENING, true, { forOldScripts: true });
  document.addEventListener('click', onClick as EventListener);
  document.addEventListener('input', onInput as EventListener);
  document.addEventListener('search', onSearch as EventListener);
  document.addEventListener('keydown', onKeydown as EventListener);
  document.body.addEventListener('htmx:afterSwap', onSwap as EventListener);
  renderRecent();
  takeOverEarlyOpen();
}

listen();
