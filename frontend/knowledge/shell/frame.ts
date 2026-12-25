/** 회사 지식 화면의 틀: 지금 탭 표시 · 위쪽 찾기 칸 · 휴대폰의 '나' 창 · 승인 대기 수 · 화면 크기. */

import { getJson } from './dom';

const ZOOM_MIN = 70;
const ZOOM_MAX = 130;

/** 휴대폰 모습으로 바뀌는 폭. CSS 의 @media 와 같은 글이어야 한다. */
export const PHONE_QUERY = '(max-width: 991.98px)';

/** FOMS 화면 크기 — layout_head.html 의 첫 그림 전 boot 와 같은 열쇠 · 같은 값 범위 · 같은 html 표시. */
function applyZoom(root: HTMLElement): void {
  const html = document.documentElement;
  const uid = root.getAttribute('data-ds-uid') || '';
  const fine = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  const key = 'foms-ui-zoom:' + (uid || 'anon') + ':' + (fine ? 'pc' : 'touch');
  html.setAttribute('data-foms-ui-zoom-key', key);
  let pct = 100;
  try {
    pct = parseInt(window.localStorage.getItem(key) || '', 10);
  } catch (e) {
    pct = 100; // 저장 막힘 = 100%
  }
  if (pct >= ZOOM_MIN && pct <= ZOOM_MAX && pct !== 100) {
    html.setAttribute('data-foms-ui-zoom', String(pct / 100));
    html.style.setProperty('--foms-ui-zoom', String(pct / 100));
  }
}

function markCurrent(root: HTMLElement): void {
  const section = root.getAttribute('data-ds-section') || '';
  root.querySelectorAll('[data-ds-tab]').forEach(function (tab) {
    const on = tab.getAttribute('data-ds-tab') === section;
    tab.classList.toggle('is-active', on);
    if (on) tab.setAttribute('aria-current', 'page');
    else tab.removeAttribute('aria-current');
  });
}

/** 승인 대기 수를 화면의 모든 자리에서 고친다. */
export function setCount(n: number): void {
  const value = Math.max(0, Number(n) || 0);
  document.querySelectorAll('[data-ds-count="inbox"]').forEach(function (node) {
    node.textContent = value > 999 ? '999+' : String(value);
    if (node.closest('[data-ds-tabs], .fb-nav-phone-count')) node.classList.toggle('f-count-primary', value > 0);
  });
}

async function refreshBadge(root: HTMLElement): Promise<void> {
  const url = root.getAttribute('data-badge-url');
  if (!url) return;
  const res = await getJson<{ total?: number }>(url);
  if (res.ok && res.data && typeof res.data.total === 'number') setCount(res.data.total);
}

function bindSearch(root: HTMLElement): void {
  const form = root.querySelector<HTMLFormElement>('[data-ds-search]');
  if (!form) return;
  form.addEventListener('submit', function (event) {
    const input = form.querySelector<HTMLInputElement>('input[name="q"]');
    const text = input ? input.value.trim() : '';
    if (!text) {
      event.preventDefault();
      if (input) input.focus();
      return;
    }
    if (input) input.value = text.slice(0, 100);
  });
}

function bindMe(root: HTMLElement): void {
  const toggle = root.querySelector<HTMLElement>('[data-ds-me-toggle]');
  const panel = root.querySelector<HTMLElement>('[data-ds-me-panel]');
  if (!toggle || !panel) return;
  const setOpen = (open: boolean): void => {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    toggle.classList.toggle('is-active', open);
  };
  toggle.addEventListener('click', function () { setOpen(Boolean(panel.hidden)); });
  document.addEventListener('click', function (event) {
    if (panel.hidden || panel.contains(event.target as Node) || toggle.contains(event.target as Node)) return;
    setOpen(false);
  });
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && !panel.hidden) {
      setOpen(false);
      toggle.focus();
    }
  });
}

export function startFrame(root: HTMLElement): void {
  applyZoom(root);
  markCurrent(root);
  bindSearch(root);
  bindMe(root);
  void refreshBadge(root);
}
