/** 태블릿 옆 서랍. 줄이나 카드를 누르면 오른쪽에 주문 내용을 연다. */

import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { clearPipe, renderPipe } from './side-sheet-pipe';

interface FragmentLoader {
  load(container: Element, url: string, options: { requestedWith: string; source: string; loadingText: string }): void;
}

interface Sheet {
  root: HTMLElement;
  title: HTMLElement;
  pipe: HTMLElement;
  body: HTMLElement;
}

/** 늘 펴 두는 서랍(주문 현황)의 표시. */
export const DOCK_SHEET_CLASS = 'foms-tablet-sheet--docked';
/** 서랍이 제 머리를 가진 내용을 받으면 공용 머리를 접는다. */
const HEADLESS_SHEET_CLASS = 'foms-tablet-sheet--headless';
const ACTIVE_ROW_CLASS = 'foms-tablet-sheet-active';
const SLIDE_OUT_MS = 360;

const MARKUP = html`
  <div class="foms-tablet-sheet__head">
    <span class="foms-tablet-sheet__title"></span>
    <button type="button" class="foms-tablet-sheet__close" aria-label="닫기">✕</button>
  </div>
  <div class="foms-tablet-sheet__pipe" hidden></div>
  <div class="foms-tablet-sheet__body"></div>`;

let sheet: Sheet | null = null;
let lastFocus: HTMLElement | null = null;
let currentOrderId: string | null = null;
let selectedRow: Element | null = null;
let hideTimer: number | null = null;

export function shownSheet(): HTMLElement | null {
  return sheet && !sheet.root.hidden ? sheet.root : null;
}

export function isDocked(): boolean {
  return !!sheet && sheet.root.classList.contains(DOCK_SHEET_CLASS);
}

/** 고른 줄이 아직 화면에 있고 그 주문을 보여 주고 있다. */
export function isShowingSelection(): boolean {
  return !!selectedRow && selectedRow.isConnected && selectedRow.getAttribute('data-order-id') === currentOrderId;
}

export function ensureSheet(): Sheet {
  if (sheet) return sheet;
  const root = document.createElement('aside');
  root.className = 'foms-tablet-sheet';
  root.setAttribute('role', 'dialog');
  // 뒤의 목록을 계속 누를 수 있다.
  root.setAttribute('aria-modal', 'false');
  root.setAttribute('aria-label', '주문 상세');
  root.tabIndex = -1;
  root.hidden = true;
  setHtml(root, MARKUP);
  document.body.appendChild(root);
  const part = (name: string): HTMLElement => root.querySelector<HTMLElement>(`.foms-tablet-sheet__${name}`) as HTMLElement;
  sheet = { root, title: part('title'), pipe: part('pipe'), body: part('body') };
  part('close').addEventListener('click', close);
  return sheet;
}

export function cancelHiding(): void {
  if (hideTimer === null) return;
  clearTimeout(hideTimer);
  hideTimer = null;
}

function markActiveRow(row: Element | null): void {
  document.querySelectorAll(`.${ACTIVE_ROW_CLASS}`).forEach((other) => other.classList.remove(ACTIVE_ROW_CLASS));
  row?.classList.add(ACTIVE_ROW_CLASS);
  selectedRow = row;
}

function load(body: HTMLElement, url: string): void {
  const loader = ask<FragmentLoader>('FomsFragmentLoader');
  if (!loader || typeof loader.load !== 'function') {
    console.error('[foms-tablet-sheet] FomsFragmentLoader 미로드 — 시트 로드 중단');
    return;
  }
  loader.load(body, url, { requestedWith: 'foms-tablet-sheet', source: 'tablet-sheet', loadingText: '주문 상세 로딩 중…' });
}

/** 줄에 `data-foms-sheet-url` 이 있으면 그 내용은 제 머리를 가진다. 없으면 주문 고치기 조각을 받는다. */
function contentOf(orderId: string, row: Element | null): { url: string; ownHead: boolean } {
  const own = row?.getAttribute('data-foms-sheet-url')?.trim();
  if (own) return { url: own, ownHead: true };
  return { url: `/api/foms/fragment/order/${encodeURIComponent(orderId)}/edit?open=erp-order`, ownHead: false };
}

function focusSheet(root: HTMLElement): void {
  try {
    root.focus({ preventScroll: true });
  } catch {
    root.focus();
  }
}

/** `noFocus` 는 서랍이 스스로 첫 줄을 고를 때 쓴다. 포커스와 스크롤을 건드리지 않는다. */
export function open(orderId: string | null, row: Element | null, { noFocus = false } = {}): void {
  if (!orderId) return;
  const content = contentOf(orderId, row);
  const { root, title, pipe, body } = ensureSheet();
  cancelHiding();
  // 열린 채로 다른 줄을 누르면 처음 자리를 그대로 둔다.
  if (root.hidden || !root.classList.contains('is-open')) lastFocus = document.activeElement as HTMLElement | null;
  root.classList.toggle(HEADLESS_SHEET_CLASS, content.ownHead);
  title.textContent = content.ownHead ? '' : '주문 상세';
  markActiveRow(row);
  renderPipe(pipe, row);
  root.hidden = false;
  // 한 프레임 뒤에 붙여야 밀려 들어오는 움직임이 보인다.
  requestAnimationFrame(() => root.classList.add('is-open'));
  currentOrderId = orderId;
  load(body, content.url);
  if (!noFocus) focusSheet(root);
}

/** 펼침과 고른 표시를 거둔다. 감추는 때는 부르는 쪽이 정한다. */
export function fold({ root, pipe }: Sheet): void {
  root.classList.remove('is-open');
  markActiveRow(null);
  clearPipe(pipe);
  currentOrderId = null;
  cancelHiding();
}

/** 늘 펴 두는 서랍은 닫히지 않는다. */
export function close(): void {
  if (!sheet || sheet.root.hidden || isDocked()) return;
  const { root, body } = sheet;
  fold(sheet);
  // 밀려 나가는 움직임이 끝난 뒤에 감춘다.
  hideTimer = window.setTimeout(() => {
    if (!root.classList.contains('is-open')) {
      root.hidden = true;
      body.innerHTML = '';
    }
    hideTimer = null;
  }, SLIDE_OUT_MS);
  if (lastFocus && typeof lastFocus.focus === 'function') lastFocus.focus({ preventScroll: true });
  lastFocus = null;
}
