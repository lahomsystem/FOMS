/** PC 거르기의 고르는 칸 다섯(단계 · 팀 · 긴급 · 경보 · 내 담당). 바꾸면 바로 그 조건으로 화면을 다시 연다. */
type Filter = HTMLSelectElement | HTMLInputElement;

/** `requestSubmit()` 은 쓰지 않는다. '검색'을 누른 것처럼 되어, 찾는 말이 있으면 방금 고른 단계와 팀이 지워진다. */
export function bindFilters(root: HTMLElement): void {
  for (const filter of root.querySelectorAll<Filter>('[data-board-filter]')) {
    filter.addEventListener('change', () => filter.form?.submit());
  }
}
