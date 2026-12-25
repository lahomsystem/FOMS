/** 정산 화면 네이버 정산 탭의 시작 파일. 이 탭을 볼 권한이 있는 사람에게만 싣는다. */

import { Board } from './channel/board';
import { setUpControls } from './channel/controls';
import { ExportMenu } from './channel/export-menu';
import { Query } from './channel/query';
import { followShell } from './channel/shell-watch';
import { fillStrip } from './channel/strip';
import { SyncWatch } from './channel/sync-watch';
import { find } from './lib/dom';
import { stopWhenRemoved } from './lib/watch';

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
  stopWhenRemoved(root, [...followShell(shell, board), stopSearch, sync.clearTimers]);
  void fillStrip(shell, root);
}

const channelRoot = find(document, '[data-settlement-ch-root]');
const shellRoot = channelRoot?.closest<HTMLElement>('[data-settlement-active-tab]');
if (channelRoot && shellRoot) start(channelRoot, shellRoot);
