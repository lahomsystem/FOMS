import { oldScriptRan } from './hub';

/**
 * 화면의 시작 함수를 뿌리마다 한 번만 부른다.
 *
 * 셸은 화면을 갈아 끼울 때마다 스크립트를 다시 돌린다. 스크립트가 실리기 전에 화면을 두 번 갈아 끼우면 같은 뿌리에서 두 번 돈다.
 *
 * 옛 코드로 이 화면을 본 탭에는 옛 스크립트가 남아 있다. 구역 스위치를 켠 뒤 그 탭에 새 화면이 들어오면 단추 하나에 두 스크립트가
 * 함께 움직이므로, 화면을 한 번 새로 읽어 옛 스크립트를 걷어 낸다. 옛 코드를 지우면 `oldScript` 도 함께 지운다.
 */
export function startScreen(selector: string, oldScript: string, start: (root: HTMLElement) => void): void {
  const root = document.querySelector<HTMLElement>(selector);
  if (!root || root.dataset.started) return;
  if (oldScriptRan(oldScript)) {
    window.location.reload();
    return;
  }
  root.dataset.started = 'true';
  start(root);
}
