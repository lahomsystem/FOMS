/** 열마다 거르는 칸에 적은 것을 위쪽 검색 폼에 실어 보낸다. */

function addHidden(form: HTMLFormElement, name: string, value: string): void {
  const input = document.createElement('input');
  input.type = 'hidden';
  input.name = name;
  input.value = value;
  form.appendChild(input);
}

function applyFilters(filters: NodeListOf<HTMLInputElement | HTMLSelectElement>): void {
  const form = document.querySelector<HTMLFormElement>('#main-filter-form');
  if (!form) return;
  const { currentStatus, currentRegion } = form.dataset;
  if (currentStatus) addHidden(form, 'status', currentStatus);
  if (currentRegion) addHidden(form, 'region', currentRegion);
  filters.forEach((filter) => {
    if (filter.value) addHidden(form, filter.name, filter.value);
  });
  form.submit();
}

export function startColumnFilter(): void {
  const filters = document.querySelectorAll<HTMLInputElement | HTMLSelectElement>('.column-filter');
  const apply = document.querySelector<HTMLElement>('#apply-column-filters-btn');
  apply?.addEventListener('click', () => applyFilters(filters));
  filters.forEach((filter) => filter.addEventListener('keydown', (event) => {
    if (!(event instanceof KeyboardEvent) || event.key !== 'Enter') return;
    event.preventDefault();
    apply?.click();
  }));
}
