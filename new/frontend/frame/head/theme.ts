/** 화면 테마(라이트 · 다크 · 시스템). 다크는 폰과 태블릿 폭에서만 켜지고 PC 는 늘 라이트다. */
import { offer } from '../../shell/hub';
import { page } from './page';
import { whenRead } from './ready';

const STORAGE_KEY = 'foms-theme';
const MOBILE_THEME_MQ = '(max-width: 991.98px)';
const DARK_MQ = '(prefers-color-scheme: dark)';
const DRAWER_ID = 'erp-mobile-menu-drawer';
const ALLOWED: Record<string, boolean> = { light: true, dark: true, system: true };

function systemTheme(): string {
  return window.matchMedia(DARK_MQ).matches ? 'dark' : 'light';
}

function isMobileThemeViewport(): boolean {
  return window.matchMedia(MOBILE_THEME_MQ).matches;
}

function readStoredPreference(): string {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored && ALLOWED[stored]) return stored;
  } catch { /* 저장소가 막혔으면 기기 설정을 따른다 */ }
  return 'system';
}

function resolveAppliedTheme(preference: string): string {
  if (!isMobileThemeViewport()) return 'light';
  return preference === 'system' ? systemTheme() : preference;
}

function syncToggleUi(preference: string): void {
  document.querySelectorAll('[data-foms-theme-option]').forEach((button) => {
    const active = button.getAttribute('data-foms-theme-option') === preference;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
}

function applyTheme(preference?: string): void {
  const chosen = preference || readStoredPreference();
  const effective = resolveAppliedTheme(chosen);
  const dark = effective === 'dark';
  const root = document.documentElement;
  root.setAttribute('data-theme', effective);
  root.setAttribute('data-theme-preference', chosen);
  root.setAttribute('data-bs-theme', effective);
  document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', dark ? 'dark' : 'light');
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#0a0c10' : '#ffffff');
  syncToggleUi(chosen);
}

const applyStored = (): void => applyTheme(readStoredPreference());

function setTheme(preference: string): void {
  if (!ALLOWED[preference]) return;
  try {
    window.localStorage.setItem(STORAGE_KEY, preference);
  } catch { /* 저장하지 못해도 이번 화면에는 적용한다 */ }
  applyTheme(preference);
}

function onClick(event: MouseEvent): void {
  const button = (event.target as Element).closest('[data-foms-theme-option]');
  if (!button) return;
  event.preventDefault();
  setTheme(button.getAttribute('data-foms-theme-option') ?? '');
}

function onDrawerShown(event: Event): void {
  if ((event.target as Element | null)?.id === DRAWER_ID) applyStored();
}

/** 옛 스크립트가 이미 듣고 있는 일은 다시 걸지 않는다. */
function bindOnce(): void {
  if (!page.__FOMS_THEME_CLICK_BOUND) {
    page.__FOMS_THEME_CLICK_BOUND = true;
    document.addEventListener('click', onClick);
  }
  if (!page.__FOMS_THEME_OFFCANVAS_BOUND) {
    page.__FOMS_THEME_OFFCANVAS_BOUND = true;
    document.addEventListener('shown.bs.offcanvas', onDrawerShown);
  }
  if (!page.__FOMS_THEME_SWAP_BOUND) {
    page.__FOMS_THEME_SWAP_BOUND = true;
    document.addEventListener('foms:main-content-swapped', applyStored);
  }
  if (!page.__FOMS_THEME_VIEWPORT_BOUND) {
    page.__FOMS_THEME_VIEWPORT_BOUND = true;
    window.matchMedia(MOBILE_THEME_MQ).addEventListener('change', applyStored);
  }
}

function init(): void {
  applyStored();
  bindOnce();
  window.matchMedia(DARK_MQ).addEventListener('change', () => {
    if (readStoredPreference() === 'system') applyTheme('system');
  });
}

export function startTheme(): void {
  offer('FomsTheme', { apply: applyTheme, init, isMobileThemeViewport, readStoredPreference, resolveAppliedTheme, set: setTheme }, { forOldScripts: true });
  whenRead(init);
}
