/** 주문 화면의 탭. PC 의 탭 줄과 휴대폰의 칩 줄이 같은 이름의 칸을 연다. */

const panelOf = (name: string): HTMLElement | null => document.querySelector(`[data-pp-tab-panel="${name}"]`);

function showTab(name: string): void {
  if (!panelOf(name)) return;
  document.querySelectorAll<HTMLElement>('[data-pp-tab-panel]').forEach((panel) => {
    panel.hidden = panel.getAttribute('data-pp-tab-panel') !== name;
  });
  document.querySelectorAll('[data-pp-tab]').forEach((button) => {
    const isOn = button.getAttribute('data-pp-tab') === name;
    button.classList.toggle('active', isOn);
    button.classList.toggle('is-active', isOn); // 휴대폰 칩 줄이 쓰는 이름
    button.setAttribute('aria-selected', String(isOn));
  });
}

function onClick(event: Event): void {
  const button = (event.target as Element).closest<HTMLButtonElement>('[data-pp-tab], [data-pp-goto-tab]');
  if (!button || button.disabled) return;
  const target = button.getAttribute('data-pp-goto-tab');
  const name = button.getAttribute('data-pp-tab') || target || '';
  showTab(name);
  if (target !== null) panelOf(name)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/** 처음에는 주소의 # 뒤에 적힌 칸을, 그런 칸이 없으면 서버가 정한 칸을 연다. */
export function bindTabs(): void {
  document.addEventListener('click', onClick);
  const hash = window.location.hash.replace('#', '');
  const first = document.querySelector('[data-pp-tabs]')?.getAttribute('data-pp-tabs');
  showTab(panelOf(hash) ? hash : first || 'order');
}
