/** 정산 화면 네이버 정산 탭의 시작 파일. 이 탭을 볼 권한이 있는 사람에게만 싣는다. */

import { Board } from './channel/board';
import { setUpControls } from './channel/controls';
import { ExportMenu } from './channel/export-menu';
import { Query } from './channel/query';
import { followShell } from './channel/shell-watch';
import { fillStrip } from './channel/strip';
import { SyncWatch } from './channel/sync-watch';
import { find } from './lib/dom';

/** 다른 화면으로 옮겨 이 화면이 사라지면 알리는 신호. */
const SCREEN_CHANGES = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'];

/** 화면이 사라지면 지켜보던 것과 기다리던 것을 모두 그만둔다. */
function stopWhenGone(root: HTMLElement, stops: readonly (() => void)[]): void {
  const swapped = (): void => {
    if (root.isConnected) return;
    for (const stop of stops) stop();
    for (const name of SCREEN_CHANGES) document.removeEventListener(name, swapped);
  };
  for (const name of SCREEN_CHANGES) document.addEventListener(name, swapped);
}

function start(root: HTMLElement, shell: HTMLElement): void {
  const syncButton = find<HTMLButtonElement>(root, '[data-settlement-ch-sync-btn]');
  const exportHost = find(root, '[data-settlement-ch-export]');
  if (root.dataset.settlementChMounted || !syncButton || !exportHost) return;
  root.dataset.settlementChMounted = '1';
  const valueOf = (name: string): string => find<HTMLSelectElement>(root, `[${name}]`)?.value ?? '';
  const query = new Query(root, valueOf('data-settlement-ch-basis'), valueOf('data-settlement-ch-granularity'));
  query.follow(shell);
  const board = new Board(root, query);
  const sync = new SyncWatch(board, syncButton);
  const stopSearch = setUpControls(board, sync, new ExportMenu(exportHost, query));
  stopWhenGone(root, [...followShell(shell, board), stopSearch, sync.clearTimers]);
  void fillStrip(shell, root);
}

const channelRoot = find(document, '[data-settlement-ch-root]');
const shellRoot = channelRoot?.closest<HTMLElement>('[data-settlement-active-tab]');
if (channelRoot && shellRoot) start(channelRoot, shellRoot);
