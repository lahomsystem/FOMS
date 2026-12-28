/** 마감과 돈 드림에 쓰는 단추. 누른 일은 탭 전체에서 듣는다. */

import { make } from '../dom';

/** 확인 끝 상자. 값은 시공자 열쇠다. 내역 창의 상자도 이 이름을 쓴다. */
export const CHECK = 'data-settlement-ip-check';
export const ACT = 'data-settlement-ip-act';
/** 누른 단추가 가리키는 시공자 열쇠. */
export const KEY = 'data-settlement-ip-key';

export function actButton(text: string, act: string, workerKey = '', className = ''): HTMLButtonElement {
  const button = make('button', `s-ops-btn ${className}`, text);
  button.type = 'button';
  button.setAttribute(ACT, act);
  if (workerKey) button.setAttribute(KEY, workerKey);
  return button;
}
