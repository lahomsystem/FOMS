/** PC 거르기의 고르는 칸 다섯(단계 · 팀 · 긴급 · 경보 · 내 담당). 바꾸면 바로 그 조건으로 화면을 다시 연다. */
type Filter = HTMLSelectElement | HTMLInputElement;

/** 서버가 그려 준 값에서 바뀌었는지 본다. */
function changed(filter: Filter): boolean {
  if (filter instanceof HTMLInputElement) return filter.checked !== filter.defaultChecked;
  const drawn = [...filter.options].filter((option) => option.defaultSelected);
  const chosen = filter.options[filter.selectedIndex];
  return drawn.length ? !drawn.includes(chosen!) : filter.selectedIndex > 0;
}

/** 뒤로 가기나 새로 고침으로 열린 화면에서는 브라우저가 전에 고른 값을 되살린다. 사람이 방금 고른 것이 아니다. */
function restoredByBrowser(): boolean {
  const [opened] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[];
  return document.readyState !== 'complete' && opened?.type !== 'navigate';
}

/** `requestSubmit()` 은 쓰지 않는다. '검색'을 누른 것처럼 되어, 찾는 말이 있으면 방금 고른 단계와 팀이 지워진다. */
export function bindFilters(root: HTMLElement): void {
  const filters = [...root.querySelectorAll<Filter>('[data-board-filter]')];
  for (const filter of filters) {
    filter.addEventListener('change', () => filter.form?.submit());
  }
  // 이 파일이 실리기 전에 고른 것은 change 를 듣지 못했으니 여기서 이어 준다.
  if (!restoredByBrowser()) filters.find(changed)?.form?.submit();
}
