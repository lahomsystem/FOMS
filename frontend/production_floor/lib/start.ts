/** 스크립트 묶음 하나를 뿌리마다 한 번만 시작한다. */

import { oldScriptRan } from '../../shell/hub';

/**
 * 생산 첫 화면은 보는 사람과 탭에 따라 스크립트 묶음을 여럿 싣는다. 그래서 묶음마다 제 이름으로 시작했다는 표시를 남긴다.
 * 옛 코드로 이 화면을 본 탭에는 옛 스크립트가 남아 있으므로 화면을 한 번 새로 읽어 걷어 낸다. 옛 코드를 지우면 이 부분도 지운다.
 */
export function startOnce(root: HTMLElement | null, name: string, oldScript: string, start: () => void): void {
  const mark = `data-started-${name}`;
  if (!root || root.hasAttribute(mark)) return;
  if (oldScriptRan(oldScript)) {
    window.location.reload();
    return;
  }
  root.setAttribute(mark, '');
  start();
}

export function startHome(root: HTMLElement | null, name: string, start: () => void): void {
  startOnce(root, name, '__FOMS_PROD_HOME', start);
}
