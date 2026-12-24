/** 완료 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { bindVisitPhotos } from './as-visit';
import { fitDesk } from './desk';
import { reload, startFeed } from './feed';
import { closeAsSheets } from './lib/as-sheet';
import { listenWhileShown } from './lib/screen-life';
import { readScreen } from './lib/state';
import { closeViewer, onBrowserBack } from './viewer';

function start(root: HTMLElement): void {
  readScreen(root);
  bindVisitPhotos(root);
  const feed = startFeed(root);
  listenWhileShown(root, {
    onBack: onBrowserBack,
    onResize: () => fitDesk(root),
    onChanged: () => reload(feed),
    onSwapped: () => {
      closeViewer(true);
      closeAsSheets();
    },
  });
}

startScreen('.erp-completion[data-completion-view]', 'FomsCompletion', start);
