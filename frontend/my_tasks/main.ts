/** 영업팀과 회계팀의 '내 할 일'의 시작 파일. 문서마다 한 번만 돈다. */
import { startActions } from './actions/start';
import { startDesk } from './desk/start';
import { openBoard } from './lib/board';
import { followChanges } from './lib/live';
import { watchPlace } from './lib/place';
import { startPhone } from './phone/start';

function start(root: HTMLElement): void {
  let isOpened = false;
  startPhone(root);
  startDesk(root);
  startActions(root);
  // 단추도 서랍도 없는 화면에서는 목록을 받지 않는다. 그런 화면에서 시작했으면 자리가 생길 때 받는다.
  watchPlace((place) => {
    if (isOpened || place === 'none') return;
    isOpened = true;
    openBoard(root.dataset.userId ?? '');
    followChanges();
  });
}

const root = document.getElementById('mytask-root');
if (root) start(root);
