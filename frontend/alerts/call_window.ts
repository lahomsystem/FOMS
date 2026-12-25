/** 긴급 호출 창과 그 안의 자리를 찾는다. 창이 없는 화면에서는 모두 null 이다. */

export const MODAL_ID = 'fomsUrgentCallModal';

export function callWindow(): HTMLElement | null { return document.getElementById(MODAL_ID); }

export function find<T extends HTMLElement = HTMLElement>(sel: string): T | null {
  const r = callWindow();
  return r ? r.querySelector<T>(sel) : null;
}

export function toggle(el: Element | null, on: boolean): void { if (el) el.classList.toggle('d-none', !on); }
