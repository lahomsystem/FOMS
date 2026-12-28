/** `− 100% +` 꼴의 조절기. 화면 크기와 글자 크기가 함께 쓴다. */

interface Shown {
  percent: number;
  atLeast: boolean;
  atMost: boolean;
}

/** 화면에 있는 조절기를 모두 지금 값으로 맞춘다. `name` 은 조각에 적힌 속성의 앞부분이다. */
export function showPercent(name: 'data-foms-fs' | 'data-foms-ui-zoom', { percent, atLeast, atMost }: Shown): void {
  document.querySelectorAll(`[${name}-ctl]`).forEach((control) => {
    const now = control.querySelector(`[${name}-reset]`);
    if (now) now.textContent = `${percent}%`;
    const down = control.querySelector<HTMLButtonElement>(`[${name}-step="-1"]`);
    const up = control.querySelector<HTMLButtonElement>(`[${name}-step="1"]`);
    if (down) down.disabled = atLeast;
    if (up) up.disabled = atMost;
  });
}

/** 조절기를 누르면 몇 칸 옮길지 알려 준다. 가운데 숫자를 누르면 처음 값으로 돌리라는 뜻으로 null 을 준다. */
export function onPercentPress(name: 'data-foms-fs' | 'data-foms-ui-zoom', change: (steps: number | null) => void): void {
  document.addEventListener('click', (event) => {
    const button = (event.target as Partial<Element> | null)?.closest?.(`[${name}-step],[${name}-reset]`);
    if (!button) return;
    event.preventDefault();
    change(button.hasAttribute(`${name}-reset`) ? null : parseInt(button.getAttribute(`${name}-step`) ?? '', 10));
  });
}

/** 처음 값이면 저장한 것을 지운다. 저장소가 막혔으면 이번 화면에만 적용된다. */
export function savePercent(key: string | null, value: number, first: number): void {
  if (!key) return;
  try {
    if (value === first) localStorage.removeItem(key);
    else localStorage.setItem(key, String(value));
  } catch { /* 저장하지 못해도 화면에는 이미 적용했다 */ }
}
