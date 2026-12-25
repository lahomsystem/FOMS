/**
 * 셸이 갈아 끼우는 화면을 뿌리마다 한 번만 시작한다.
 *
 * 옛 코드로 목록이나 입금 화면을 본 탭에서는 옛 스크립트가 화면이 바뀔 때마다 다시 시작하려 든다. 옛 스크립트는 뿌리의
 * 표시(`oldMark`)를 보고 비켜 가므로 새 코드도 같은 표시를 단다. 옛 스크립트가 먼저 시작했으면 화면을 한 번 새로 읽어 걷어 낸다.
 * 옛 코드를 지우면 `oldMark` 도 함께 지운다.
 */
export function startOnce(selector: string, start: (root: HTMLElement) => void, oldMark?: string): void {
  const root = document.querySelector<HTMLElement>(selector);
  if (!root || root.dataset.started) return;
  if (oldMark && root.dataset[oldMark]) {
    window.location.reload();
    return;
  }
  if (oldMark) root.dataset[oldMark] = '1';
  root.dataset.started = 'true';
  start(root);
}
