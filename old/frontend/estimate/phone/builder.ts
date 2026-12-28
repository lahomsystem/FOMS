/** 휴대폰 화면의 뼈대. 큰 화면의 칸을 새로 만들지 않고 옮겨 담으므로 셈과 저장은 그대로 돌아간다. */
import { html, setHtml, type Html } from '../../shell/html';
import { resetFormToNew } from '../list/reset-form';
import { closeEditor, moveEditorHome, openEditor, setEditorBox, syncEditorPrice } from './editor';
import { watchRows } from './mirror';

function made(tag: string, className: string, content: Html): HTMLElement {
  const element = document.createElement(tag);
  element.className = className;
  setHtml(element, content);
  return element;
}

function editorBox(): HTMLElement {
  const box = made('div', 'wd-editor-wrap', html`
    <div class="wd-editor"><div class="wd-editor__inner">
      <div class="wd-editor__head">
        <div><div class="wd-editor__title">새 견적</div><div class="wd-editor__sub" data-wd-esub></div></div>
        <button type="button" class="wd-editor__close" data-wd-eclose aria-label="닫기">✕</button>
      </div>
    </div></div>`);
  setEditorBox(box);
  return box;
}

/** 위에서부터 고객명 · 총 견적 · 편집 상자 · 담은 견적. */
export function buildMaster(): void {
  const customer = made('div', 'wd-cust', html`<span class="wd-cust__ic">👤</span>`);
  const name = document.getElementById('customerName');
  if (name) customer.append(name);
  const total = made('div', 'wd-hero', html`
    <div class="wd-hero__label">총 견적 (현재)</div>
    <div class="wd-hero__val" data-wd-hero>0원</div>
    <div class="wd-hero__meta"><span class="wd-hero__pill" data-wd-hero-count>견적 0건</span><span class="wd-hero__pill" data-wd-hero-coupon>쿠폰가 미적용</span></div>`);
  const master = document.createElement('div');
  master.className = 'wd-master';
  master.append(customer, total, editorBox(), made('div', 'wd-cart-head', html`<span class="wd-cart-head__t">담은 견적</span>`));
  const list = document.getElementById('estimatesListContainer');
  if (list) master.append(list);
  document.querySelector('.wd-mhead')!.after(master);
}

function section(title: string, containerId: string, key: string): HTMLElement {
  const part = made('div', 'wd-esec', html`<div class="wd-esec__head">${title}<span class="wd-esec__badge" data-esec-badge="${key}"></span></div>`);
  part.dataset.esec = key;
  const field = document.getElementById(containerId)?.closest('.mb-3');
  if (field) part.append(field);
  return part;
}

function settings(): HTMLElement {
  const part = made('details', 'wd-esheet-settings', html`
    <summary>⚙ 할인 · 배송 설정<span class="wd-esheet-settings__chev">▾</span></summary>
    <div class="wd-esheet-settings__body"></div>`);
  for (const selector of ['.border-left-info', '.border-left-warning']) {
    const card = document.querySelector(selector);
    if (card) part.lastElementChild!.append(card.closest('.col-12') ?? card);
  }
  return part;
}

export function fillEditor(): void {
  document.querySelector('.wd-editor__inner')?.append(
    section('🧱 구성', 'baseComponentsContainer', 'base'),
    section('➕ 옵션', 'additionalOptionsContainer', 'opt'),
    section('📝 비고', 'notesContainer', 'note'),
    settings(),
  );
  document.querySelector('[data-wd-eclose]')?.addEventListener('click', closeEditor);
  const price = document.getElementById('finalPrice');
  if (price) watchRows(price, syncEditorPrice, { characterData: true, subtree: true });
  syncEditorPrice();
}

/** 아래에 붙은 단추. 큰 화면의 단추를 대신 눌러 준다. */
export function buildBottomBar(): void {
  const bar = made('div', 'wd-fab', html`
    <button type="button" class="wd-fab__save wd-fab__cart" data-wd-save aria-label="견적 저장">💾</button>
    <button type="button" class="wd-fab__new wd-fab__cart" data-wd-new>＋ 새 견적 만들기</button>
    <div class="wd-fab__edit">
      <div class="wd-fab__sum"><span class="wd-fab__sum-l">이 견적</span><span class="wd-fab__sum-v" data-wd-efinal>0원</span></div>
      <button type="button" class="wd-fab__done" data-wd-edone>완료</button>
    </div>`);
  document.body.append(bar);
  const press = (selector: string, act: () => void): void => bar.querySelector(selector)!.addEventListener('click', act);
  press('[data-wd-save]', () => document.getElementById('saveEstimateBtn')?.click());
  press('[data-wd-new]', () => {
    resetFormToNew();
    moveEditorHome();
    openEditor('새 견적');
  });
  press('[data-wd-edone]', () => {
    document.getElementById('addEstimateBtn')?.click();
    closeEditor();
  });
}

/** 비고는 접어 두고 누르면 편다. */
export function foldNotes(): void {
  const part = document.querySelector<HTMLElement>('.wd-esec[data-esec="note"]');
  const head = part?.querySelector<HTMLElement>('.wd-esec__head');
  if (!part || !head) return;
  part.dataset.wdDisclosureReady = '1';
  part.classList.add('wd-esec--collapsible', 'wd-esec--collapsed');
  for (const [name, value] of [['role', 'button'], ['tabindex', '0'], ['aria-expanded', 'false']] as const) head.setAttribute(name, value);
  const toggle = (): void => {
    const folded = part.classList.toggle('wd-esec--collapsed');
    head.setAttribute('aria-expanded', String(!folded));
  };
  head.addEventListener('click', toggle);
  head.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    toggle();
  });
}
