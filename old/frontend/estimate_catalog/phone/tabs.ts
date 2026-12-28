/** 휴대폰 제품 설정의 탭 셋. 한 번에 하나만 보인다. */

export type Tab = 'product' | 'option' | 'note';

export const TABS: readonly { key: Tab; label: string; add: string }[] = [
  { key: 'product', label: '제품', add: '＋ 제품 추가' },
  { key: 'option', label: '추가옵션', add: '＋ 옵션 추가' },
  { key: 'note', label: '비고', add: '＋ 비고 추가' },
];

const REMEMBERED = 'wdpsMobileTab';
let active = 'product';

export function rememberedTab(): string {
  active = sessionStorage.getItem(REMEMBERED) || 'product';
  return active;
}

export function activeTab(): Tab {
  return active as Tab;
}

function remember(key: string): void {
  try {
    sessionStorage.setItem(REMEMBERED, key);
  } catch (error) {
    // 저장 공간을 막아 둔 휴대폰에서는 다음에 열 때 첫 탭이 뜰 뿐이다.
    console.warn('보던 탭을 기억하지 못했습니다.', error);
  }
}

export function showTab(key: string): void {
  active = key;
  remember(key);
  document.querySelectorAll<HTMLElement>('.wdps-tab').forEach((tab) => tab.classList.toggle('is-active', tab.dataset.psTab === key));
  document.querySelectorAll<HTMLElement>('.wdps-panel').forEach((panel) => panel.classList.toggle('is-active', panel.dataset.psPanel === key));
  const add = document.querySelector('[data-ps-add]');
  if (add) add.textContent = TABS.find((tab) => tab.key === key)?.add ?? '';
}

export function showCount(key: Tab, count: number): void {
  const badge = document.querySelector(`[data-ps-count="${key}"]`);
  if (badge) badge.textContent = String(count);
}
