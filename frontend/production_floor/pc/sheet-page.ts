/** PC 도면 목록 창과 지금 연 공정. 창은 첫 화면과 작업 시트에 하나씩 있다. */

import { type PartSheet, pcSheetWrite } from '../lib/sheet-links';

export const root = (document.querySelector('[data-foms-prod-home]')
  ?? document.querySelector('[data-foms-prod-sheet-page]')) as HTMLElement;

export const box = root?.querySelector('[data-foms-pc-sheet-box]') as HTMLElement;

export const ACT = 'data-foms-pc-sheet-act';

export const state = {
  id: '',
  part: '',
  opener: null as HTMLElement | null,
  sheet: null as PartSheet | null,
  /** 열고 닫을 때마다 는다. 늦게 온 답이 지금 연 창의 것인지 가린다. */
  turn: 0,
  busy: false,
  busyTimer: 0,
  /** 이 창에서 저장한 것이 있다. */
  dirty: false,
  /** 닫을 때 화면을 다시 받아야 한다. */
  reload: false,
  /** 줄마다 마지막으로 그린 내용. */
  drawn: new Map<string, string>(),
};

/** 창 안의 칸. `piece('rows')` 는 `data-foms-pc-sheet-rows` 다. */
export const piece = (name: string): HTMLElement => box.querySelector(`[data-foms-pc-sheet-${name}]`) as HTMLElement;

export const closeButton = (): HTMLElement => box.querySelector('.fpc-sheet__x') as HTMLElement;

export const canWrite = (): boolean => (
  box.getAttribute('data-edit') === '1' && Boolean(state.sheet?.can_write) && pcSheetWrite() !== null);

export function say(text: string): void {
  piece('msg').textContent = text;
}

/** 글이 없으면 칸을 숨긴다. */
export function setNote(name: string, text?: string | null): void {
  const note = piece(name);
  note.textContent = text ?? '';
  note.hidden = !text;
}
