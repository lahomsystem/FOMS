/** 주문 여럿 고르기를 시험할 태블릿 화면을 만들고, 직원이 누르고 보는 일을 대신한다. */

import { afterEach, beforeEach, expect, vi, type Mock } from 'vitest';
import { need, textOf } from '../../support/screen';

export const BAR = '.foms-tablet-bulk-bar';
export const SWAPS = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'];

/** 가로로 놓고 손가락으로 쓰는 화면. 시험이 돌려 볼 수 있다. */
class Tablet extends EventTarget {
  matches = true;
  turn(landscape: boolean): void {
    this.matches = landscape;
    this.dispatchEvent(new Event('change'));
  }
}

export let tablet: Tablet;
/** 줄을 누르면 옆 창을 여는 스크립트. 문서까지 올라온 클릭을 듣는다. */
export let openSheet: Mock<() => void>;

beforeEach(() => {
  vi.useFakeTimers();
  tablet = new Tablet();
  vi.stubGlobal('matchMedia', () => tablet);
  document.body.style.setProperty('--foms-tablet-ui', 'ready');
  openSheet = vi.fn<() => void>();
  document.addEventListener('click', openSheet);
});

afterEach(() => {
  document.removeEventListener('click', openSheet);
  document.body.replaceChildren();
  announceSwap();
  document.body.removeAttribute('style');
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

export function announceSwap(names = SWAPS): void {
  for (const name of names) document.dispatchEvent(new Event(name));
}

export function rowOf(id: number, checkbox = '<input type="checkbox" class="erp-grid-order-check">'): string {
  return `<tr class="erp-main-row" data-order-id="${id}"><td>${checkbox}</td><td class="name">홍길동</td><td><button type="button">상세</button></td></tr>`;
}

/** 셸이 현황판을 새로 끼우고 스크립트를 돌린다. */
export async function open(rows = [1, 2, 3].map((id) => rowOf(id)).join('')): Promise<void> {
  const root = document.createElement('div');
  root.className = 'erp-dashboard-orders';
  root.innerHTML = `<select id="erp-grid-bulk-status"><option>실측</option></select>
    <table id="erp-grid"><thead><tr><th><input type="checkbox" id="erp-grid-select-all"></th></tr></thead><tbody>${rows}</tbody></table>`;
  document.body.append(root);
  await runScript();
}

export async function runScript(): Promise<void> {
  vi.resetModules();
  await import('../../../../frontend/board/main');
}

export const row = (id: number): HTMLElement => need(document, `[data-order-id="${id}"]`);
export const nameOf = (id: number): HTMLElement => need(row(id), '.name');
export const boxOf = (id: number): HTMLInputElement => need<HTMLInputElement>(row(id), 'input');

export function point(target: HTMLElement, type: string, init: PointerEventInit = {}): void {
  target.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerType: 'touch', clientX: 100, clientY: 100, ...init }));
}

export function hold(target: HTMLElement, ms = 500, init: PointerEventInit = {}): void {
  point(target, 'pointerdown', init);
  vi.advanceTimersByTime(ms);
}

export function release(target: HTMLElement): void {
  point(target, 'pointerup');
  target.click();
}

export function longPress(target: HTMLElement): void {
  hold(target);
  release(target);
}

export function tap(target: HTMLElement): void {
  point(target, 'pointerdown');
  release(target);
}

/** 고른 주문 번호. 색을 칠한 줄도 같아야 한다. */
export function chosen(): number[] {
  const rows = Array.from(document.querySelectorAll<HTMLElement>('.erp-main-row'));
  const checked = rows.filter((each) => each.querySelector('input')?.checked);
  expect(rows.filter((each) => each.classList.contains('foms-tablet-bulk-selected'))).toEqual(checked);
  return checked.map((each) => Number(each.dataset.orderId));
}

/** 떠 있는 바의 글. 떠 있지 않으면 null 이다. */
export function barText(): string | null {
  const shown = document.querySelector(`${BAR}:not([hidden])`) !== null;
  expect(document.body.classList.contains('foms-tablet-bulk-mode')).toBe(shown);
  return shown ? textOf(document, `${BAR}:not([hidden]) .foms-tablet-bulk-bar__count`) : null;
}
