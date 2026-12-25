/** 단추 둘짜리 확인 창. 작업 시트와 첫 화면의 여러 단추가 함께 쓴다. */

import { ask, offer } from '../../shell/hub';
import type { ConfirmOptions } from '../lib/sheet-links';
import { words } from '../lib/links';
import { T } from '../lib/words';
import { loopFocus } from './parts-focus';

/** 창을 연 두 번 누름의 둘째 누름이 창 안의 단추까지 누르지 않게 이 시간(ms) 동안 버린다. */
const GUARD_MS = 400;
const YES = 'data-foms-sheet-confirm-yes';
const NO = 'data-foms-sheet-confirm-no';

interface Opened extends ConfirmOptions {
  box: HTMLElement;
  at: number;
}

/** 셸이 화면을 갈아 끼운 바로 뒤에는 앞 화면의 묶음이 새 화면의 창을 열 수 있다. 새 묶음이 그 창을 이어받게 문서에 둔다. */
const STATE = 'FomsSheetConfirmState';
const state = ask<{ opened: Opened | null }>(STATE) ?? { opened: null };

export function keepConfirm(): void {
  offer(STATE, state);
}

/** 떠난 화면의 창만 잊는다. */
export function forgetConfirm(): void {
  if (!state.opened?.box.isConnected) state.opened = null;
}

function close(agreed: boolean): void {
  if (!state.opened) return;
  const { box, opener, go, cancel } = state.opened;
  state.opened = null;
  box.hidden = true;
  box.setAttribute('aria-hidden', 'true');
  if (opener?.isConnected) opener.focus();
  if (agreed) go();
  else cancel?.();
}

function setText(box: Element, name: string, text: string): void {
  const node = box.querySelector<HTMLElement>(`[${name}]`);
  if (node) node.textContent = text;
}

export function openConfirm(options: ConfirmOptions): boolean {
  const box = document.querySelector<HTMLElement>('[data-foms-sheet-confirm]');
  if (!box) return false;
  state.opened = { ...options, box, at: Date.now() };
  setText(box, 'data-foms-sheet-confirm-title', options.title);
  setText(box, YES, options.yes);
  const body = box.querySelector<HTMLElement>('[data-foms-sheet-confirm-body]');
  if (body) {
    body.textContent = options.body || '';
    body.hidden = !options.body;
  }
  box.hidden = false;
  box.setAttribute('aria-hidden', 'false');
  // 어두운 바탕에도 같은 표시가 있어 단추만 고른다.
  const no = box.querySelector<HTMLElement>(`[${NO}].foms-btn`);
  if (no) {
    // 영어로는 '취소'가 다른 단추의 글과 겹쳐 '닫기'를 쓴다.
    no.textContent = words()?.on?.() ? T(options.no || '닫기') : options.no || '취소';
    no.focus();
  }
  return true;
}

/** 확인 창의 단추나 바탕을 누른 것이면 true. */
export function pressConfirm(target: Element): boolean {
  const { opened } = state;
  const hit = target.closest(`[${YES}], [${NO}]`);
  if (hit && opened?.box.contains(hit) && Date.now() - opened.at >= GUARD_MS) close(hit.hasAttribute(YES));
  return hit !== null;
}

export function onConfirmKey(event: KeyboardEvent): void {
  const { opened } = state;
  if (!opened?.box.isConnected) return;
  if (event.key === 'Escape') close(false);
  else if (event.key === 'Tab') loopFocus(event, Array.from(opened.box.querySelectorAll<HTMLElement>('button.foms-btn')));
}
