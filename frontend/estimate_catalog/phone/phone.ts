/** 휴대폰에서 보는 제품 설정. 큰 화면을 감추고 탭과 카드로 다시 보여 준다. */
import { html, setHtml } from '../../shell/html';
import { listPanel, productPanel } from './cards';
import { buildSheets, openEmptySheet } from './sheet';
import { activeTab, rememberedTab, showTab, TABS } from './tabs';

const PHONE = '(max-width: 991.98px)';
let built = false;

function buildHead(): void {
  const calculator = document.querySelector('.container-fluid a.btn-info[href]')?.getAttribute('href') ?? '/wdcalculator';
  const head = document.createElement('header');
  head.className = 'wdps-head';
  setHtml(head, html`
    <button type="button" class="wdps-icon" data-ps-back aria-label="뒤로">‹</button>
    <div class="wdps-head__title">제품 설정</div>
    <a class="wdps-icon" data-ps-calc aria-label="견적 계산기" href="${calculator}">🧮</a>`);
  document.body.prepend(head);
  head.querySelector('[data-ps-back]')!.addEventListener('click', () => {
    if (window.history.length > 1) window.history.back();
    else window.location.href = calculator;
  });
}

function buildShell(): void {
  const shell = document.createElement('div');
  shell.className = 'wdps-shell';
  setHtml(shell, html`
    <div class="wdps-tabs" role="tablist">${TABS.map(({ key, label }) => html`<button type="button" class="wdps-tab" data-ps-tab="${key}">${label} <span class="wdps-tab__n" data-ps-count="${key}">0</span></button>`)}</div>
    <div class="wdps-body"></div>
    <div class="wdps-addbar"><button type="button" class="wdps-btn wdps-btn--primary wdps-btn--full" data-ps-add></button></div>`);
  document.body.append(shell);
  shell.querySelectorAll<HTMLElement>('.wdps-tab').forEach((tab) => tab.addEventListener('click', () => showTab(tab.dataset.psTab!)));
  shell.querySelector('[data-ps-add]')!.addEventListener('click', () => openEmptySheet(activeTab()));
}

function build(): void {
  if (built) return;
  built = true;
  const first = rememberedTab();
  document.body.classList.add('ps-mobile');
  buildHead();
  buildShell();
  buildSheets();
  document.querySelector('.wdps-body')!.append(productPanel(), listPanel('option'), listPanel('note'));
  showTab(first);
}

/** 큰 화면으로 열었다가 창을 줄여도 그때 휴대폰 모양이 된다. 한 번 된 뒤에는 되돌리지 않는다. */
export function startPhone(): void {
  const phone = window.matchMedia(PHONE);
  if (phone.matches) build();
  phone.addEventListener('change', (event) => {
    if (event.matches) build();
  });
}
