/** 검색 창의 칸들. 화면을 갈아 끼우면 칸도 새로 생기므로 쓸 때마다 다시 찾는다. */

export function getDialog() {
  return document.getElementById('foms-search-overlay') as HTMLDialogElement | null;
}

export function getInput() {
  return document.getElementById('foms-search-input') as HTMLInputElement | null;
}

export function getGroupInput() {
  return document.getElementById('foms-search-group') as HTMLInputElement | null;
}

export function getResultsWrap() {
  return document.getElementById('foms-search-results-wrap');
}

export function getResultsRoot() {
  return document.getElementById('foms-search-results');
}

export function getRecentList() {
  return document.getElementById('foms-search-recent-list');
}
