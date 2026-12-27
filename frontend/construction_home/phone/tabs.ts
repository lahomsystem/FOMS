/** 현장 상세의 도면 · 정보 · 완료 탭. 링크라서 스크립트가 없어도 서버가 같은 탭을 그린다. */
const TABS = ['drawing', 'info', 'done'];

function setTab(root: HTMLElement, key: string): void {
  root.setAttribute('data-fld-tab', key);
  for (const tab of root.querySelectorAll('[data-fld-tab-key]')) {
    const on = tab.getAttribute('data-fld-tab-key') === key;
    tab.classList.toggle('fld-detail__tab--active', on);
    tab.setAttribute('aria-selected', on ? 'true' : 'false');
  }
  for (const panel of root.querySelectorAll<HTMLElement>('[data-fld-panel]')) {
    panel.hidden = panel.getAttribute('data-fld-panel') !== key;
  }
}

/** 새로 읽어도 같은 탭이 열리게 주소를 맞춘다. 뒤로 가기 줄은 늘리지 않는다. */
function syncTabInUrl(key: string): void {
  try {
    const url = new URL(window.location.href);
    if (url.searchParams.get('tab') === key) return;
    url.searchParams.set('tab', key);
    window.history.replaceState(window.history.state, '', url.toString());
  } catch (error) {
    console.warn('탭은 바꿨지만 주소를 맞추지 못했습니다.', error);
  }
}

export function onTabClick(event: Event, tab: HTMLElement): void {
  const root = tab.closest<HTMLElement>('[data-fld-detail]');
  const key = tab.getAttribute('data-fld-tab-key') ?? '';
  if (!root || !TABS.includes(key)) return;
  event.preventDefault();
  setTab(root, key);
  syncTabInUrl(key);
}

/** 좌우 화살표로 옆 탭을 연다. 끝에서는 반대쪽 끝으로 돈다. */
export function onTabKeydown(event: KeyboardEvent, tab: HTMLElement): void {
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
  const list = tab.closest('[role="tablist"]');
  if (!list) return;
  const tabs = Array.from(list.querySelectorAll<HTMLElement>('[data-fld-tab-key]'));
  const step = event.key === 'ArrowRight' ? 1 : tabs.length - 1;
  const next = tabs[(tabs.indexOf(tab) + step) % tabs.length];
  event.preventDefault();
  next?.focus();
  next?.click();
}
