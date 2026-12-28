/** 태블릿 표의 행 높이(40 · 48 · 56)를 고른다. 높이와 단추를 언제 보일지는 CSS 가 정하고, 여기서는 고른 값을 표에 적는다. */
import { page } from './page';
import { whenRead } from './ready';

const STORAGE_KEY = 'foms_tablet_density';
const ALLOWED = ['40', '48', '56'];
const DEFAULT_DENSITY = '48';
const TOGGLE = '.foms-density-toggle';
const BUTTON = '.foms-density-toggle__btn';

function readStored(): string {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored !== null && ALLOWED.includes(stored) ? stored : DEFAULT_DENSITY;
  } catch {
    return DEFAULT_DENSITY;
  }
}

function writeStored(value: string): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, value);
  } catch { /* 저장하지 못하면 다음 줄에서 전에 저장한 값이 다시 붙는다 */ }
}

function applyToTargets(toggle: Element, value: string): void {
  const selector = toggle.getAttribute('data-density-target');
  if (!selector) return;
  try {
    document.querySelectorAll(selector).forEach((target) => target.setAttribute('data-foms-density', value));
  } catch (error) {
    console.warn('[foms-density-toggle] 잘못된 data-density-target 셀렉터 — 무시', selector, error);
  }
}

function syncButtons(toggle: Element, value: string): void {
  toggle.querySelectorAll(BUTTON).forEach((button) => {
    const on = button.getAttribute('data-density') === value;
    button.classList.toggle('is-active', on);
    button.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
}

function restoreAll(): void {
  const value = readStored();
  document.querySelectorAll(TOGGLE).forEach((toggle) => {
    applyToTargets(toggle, value);
    syncButtons(toggle, value);
  });
}

function onClick(event: MouseEvent): void {
  const button = (event.target as Partial<Element> | null)?.closest?.(BUTTON);
  const value = button?.getAttribute('data-density');
  if (!button?.closest(TOGGLE) || !value || !ALLOWED.includes(value)) return;
  event.preventDefault();
  writeStored(value);
  restoreAll();
}

export function startDensity(): void {
  if (page.__FOMS_DENSITY_TOGGLE_BOUND) return;
  page.__FOMS_DENSITY_TOGGLE_BOUND = true;
  document.addEventListener('click', onClick);
  document.addEventListener('foms:erp-shell-fragment-swapped', restoreAll);
  document.addEventListener('foms:main-content-swapped', restoreAll);
  whenRead(restoreAll);
}
