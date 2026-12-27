/** 지금 탭과 찾는 말을 읽고, 거르는 값을 지킨 채 이 화면의 주소를 만든다. */

const settings = (): DOMStringMap => document.getElementById('as-dashboard-config')?.dataset ?? {};

export const currentAsTab = settings().currentAsTab || 'incomplete';

/** 빈칸을 빼고 소문자로 바꾼 찾는 말. */
export function getSearchQueryCompact(): string {
  return settings().searchQueryCompact || '';
}

const KEPT = ['tab', 'focus_order', 'sort_dir', 'mine', 'status', 'billing', 'q', 'date'];

/** 지금 주소의 거르는 값에 `overrides` 를 얹는다. 빈 값은 뺀다. 쪽 번호는 지키지 않아 첫 쪽으로 간다. */
export function buildAsDashboardUrl(overrides: Record<string, string | number | null | undefined> = {}): string {
  const currentParams = new URLSearchParams(window.location.search);
  const params = new URLSearchParams();
  KEPT.forEach((key) => {
    const value = currentParams.get(key);
    if (value) params.set(key, value);
  });
  Object.entries(overrides).forEach(([key, value]) => {
    if (value == null || value === '') params.delete(key);
    else params.set(key, String(value));
  });
  params.delete('page');
  const queryString = params.toString();
  return queryString ? `/erp/as?${queryString}` : '/erp/as';
}
