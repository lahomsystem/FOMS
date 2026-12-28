/** 화면을 받는 동안 본문을 덮는 로딩 표시. */
import { html, setHtml } from '../../shell/html';

const WRAPPED = 'data-foms-erp-shell-wrapped';
const OVERLAY_ID = 'foms-erp-shell-loading-overlay';
const SPINNER = html`<div class="spinner-border text-primary" role="status"><span class="visually-hidden">로딩 중</span></div>`;

/** 본문을 한 번만 감싸고 그 옆에 로딩 표시를 둔다. 본문 안에 두면 화면을 갈아 끼울 때 함께 지워진다. */
export function ensureShellMainWrap(): HTMLElement | null {
  const main = document.getElementById('main-content');
  if (!main || main.getAttribute(WRAPPED) === '1') return main;
  const wrap = document.createElement('div');
  wrap.className = 'foms-erp-shell-main-wrap';
  wrap.id = 'foms-erp-shell-main-wrap';
  main.before(wrap);
  const overlay = document.createElement('div');
  overlay.id = OVERLAY_ID;
  overlay.className = 'foms-erp-shell-loading-overlay';
  overlay.setAttribute('aria-hidden', 'true');
  setHtml(overlay, SPINNER);
  wrap.append(main, overlay);
  main.setAttribute(WRAPPED, '1');
  return main;
}

export function setShellFragmentLoading(on: boolean): void {
  const main = ensureShellMainWrap();
  const overlay = document.getElementById(OVERLAY_ID);
  if (!main || !overlay) return;
  overlay.classList.toggle('is-active', on);
  overlay.setAttribute('aria-hidden', String(!on));
  if (on) main.setAttribute('aria-busy', 'true');
  else main.removeAttribute('aria-busy');
}

/** 옮겨 가기 전에 먼저 본문을 덮어 옛 목록이 보이지 않게 한다. */
export function beginShellNavigationPending(): void {
  setShellFragmentLoading(true);
}
