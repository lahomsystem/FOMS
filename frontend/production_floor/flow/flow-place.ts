/** 지금 화면이 어느 탭의 어떤 판인지. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { type Board, board } from '../lib/links';

const tab = (): string => attr(root, 'data-foms-home-tab');

export const isMineTab = (): boolean => tab() === 'mine';
export const isCrewTab = (): boolean => tab() === 'crew';

/** 이 화면의 도면 판. 떠난 화면의 판이 남아 있을 수 있어 뿌리를 견준다. */
export function boardHere(): Board | null {
  const found = board();
  return found?.root === root ? found : null;
}

/** 담은 카드가 옮겨 갈 탭. 판이 없는 화면은 빈 글이다. */
export const flowTab = (): string => boardHere()?.cfg.flow?.tab ?? '';

/** 직원이 제 파트의 도면을 담는 판. 담은 카드는 '내 공정'으로 옮겨 간다. */
export const isPickBoard = (): boolean => flowTab() === 'mine' && boardHere()?.cfg.mode === 'part';
