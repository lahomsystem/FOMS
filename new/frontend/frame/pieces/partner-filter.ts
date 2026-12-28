/**
 * 위 줄의 협력사 고르기. 위 줄은 화면을 갈아 끼워도 남으므로, 열 때마다 지금 주소에 맞춰 링크를 다시 만든다.
 * 받아 주는 화면 목록은 `foms/services/common/partner_order_filter.py` 와 같이 고친다.
 */

import { once } from './once';

type WithBootstrap = Window & { bootstrap?: { Offcanvas: { getOrCreateInstance(element: Element): { show(): void } } } };

const PATHS = ['/', '/erp/dashboard', '/erp/dashboard/', '/erp/measurement', '/erp/drawing-workbench',
  '/erp/production/home', '/erp/shipment', '/erp/as', '/erp/construction/dashboard',
  '/erp/completion', '/erp/settlement', '/erp/history/'];
const RESET_KEYS = ['page', 'order', 'focus_order', 'view', 'mobile_chunk', 'from_history', 'from_dashboard'];
const SHEET_ID = 'foms-partner-filter-sheet';

function refreshLinks(): void {
  const supported = PATHS.indexOf(window.location.pathname) !== -1;
  const path = supported ? window.location.pathname : '/erp/dashboard';
  const params = new URLSearchParams(supported ? window.location.search : '');
  RESET_KEYS.forEach((key) => { params.delete(key); });
  document.querySelectorAll('[data-foms-partner-choice]').forEach((link) => {
    params.set('partner_org', link.getAttribute('data-foms-partner-choice') as string);
    link.setAttribute('href', `${path}?${params.toString()}`);
  });
}

function element(tag: string, className: string): HTMLElement {
  const made = document.createElement(tag);
  made.className = className;
  return made;
}

function header(): HTMLElement {
  const made = element('div', 'offcanvas-header');
  const title = element('h2', 'offcanvas-title h5');
  title.id = `${SHEET_ID}-title`;
  title.textContent = '협력사 주문 보기';
  const close = element('button', 'btn-close') as HTMLButtonElement;
  close.type = 'button';
  close.setAttribute('data-bs-dismiss', 'offcanvas');
  close.setAttribute('aria-label', '닫기');
  made.append(title, close);
  return made;
}

/** 위 줄의 목록을 그대로 베껴 담는다. */
function body(): HTMLElement {
  const made = element('div', 'offcanvas-body');
  const list = element('div', 'list-group');
  document.querySelectorAll('header.layout-header [data-foms-partner-choice]').forEach((link) => {
    const choice = link.cloneNode(true) as Element;
    choice.className = `list-group-item list-group-item-action${link.classList.contains('active') ? ' active' : ''}`;
    list.appendChild(choice);
  });
  made.appendChild(list);
  return made;
}

function buildSheet(): HTMLElement {
  const sheet = element('div', `offcanvas offcanvas-bottom ${SHEET_ID}`);
  sheet.id = SHEET_ID;
  sheet.tabIndex = -1;
  sheet.setAttribute('aria-labelledby', `${SHEET_ID}-title`);
  sheet.append(header(), body());
  document.body.appendChild(sheet);
  return sheet;
}

function openMobileSheet(): void {
  refreshLinks();
  const sheet = document.getElementById(SHEET_ID) || buildSheet();
  (window as WithBootstrap).bootstrap!.Offcanvas.getOrCreateInstance(sheet).show();
}

once('__FOMS_PARTNER_FILTER_BOUND', () => {
  document.addEventListener('show.bs.dropdown', (event) => {
    if ((event.target as Element).id === 'global-partner-filter-btn') refreshLinks();
  });
  document.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target.closest('[data-foms-partner-choice]')) refreshLinks();
    if (target.closest('[data-foms-partner-open]')) openMobileSheet();
  }, true);
});
