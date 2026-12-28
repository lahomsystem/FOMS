/**
 * 집중 모드. 정산 화면만 남기고 위쪽 공통 메뉴를 접는다.
 * 감추는 일은 CSS 가 맡고, 여기서는 `body` 의 클래스와 단추 표시만 바꾼다. 고른 것은 이 브라우저에 남는다.
 */

import { closestTo, findAll } from '../lib/dom';

const FOCUS_CLASS = 'foms-settle-focus';
const STORAGE_KEY = 'foms.settlement.focus';

function isOn(): boolean {
  return document.body.classList.contains(FOCUS_CLASS);
}

function readSaved(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === '1';
  } catch {
    return false; // 저장소를 막아 둔 브라우저에서는 기억만 못 한다.
  }
}

function save(on: boolean): void {
  try {
    if (on) window.localStorage.setItem(STORAGE_KEY, '1');
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    return; // 저장소를 막아 둔 브라우저에서도 이번 화면에서는 그대로 켜고 끈다.
  }
}

function syncButtons(): void {
  for (const button of findAll(document, '[data-settlement-focus]')) {
    button.setAttribute('aria-pressed', String(isOn()));
  }
}

function setFocusMode(on: boolean): void {
  document.body.classList.toggle(FOCUS_CLASS, on);
  save(on);
  syncButtons();
}

/** Esc 를 누르면 집중 모드를 끝낸다. */
export function leaveFocusOnEscape(event: KeyboardEvent): void {
  if (event.key === 'Escape' && isOn()) setFocusMode(false);
}

/** 켜고 끄는 단추를 잇고, 지난번에 켜 두었으면 다시 켠다. */
export function setUpFocusMode(root: HTMLElement): void {
  root.addEventListener('click', (event) => {
    if (closestTo(event, '[data-settlement-focus]')) setFocusMode(!isOn());
    else if (closestTo(event, '[data-settlement-focus-exit]')) setFocusMode(false);
  });
  if (readSaved()) setFocusMode(true);
  else syncButtons();
}
