/** 도면 카드 판. 뒤의 것이 앞의 것이 내놓은 함수를 쓰거나 감싸므로 차례를 바꾸지 않는다. */

import { startCancel } from '../board/cancel';
import { startClaim } from '../board/claim';
import { startCrew } from '../board/crew';
import { startFinish } from '../board/finish';
import { startFresh } from '../board/fresh';
import { startGive } from '../board/give';
import { startInspectPhotos } from '../board/inspect-photos';
import { startInspectUpload } from '../board/inspect-upload';
import { startLive } from '../board/live';
import { startModal } from '../board/modal';
import { startNear } from '../board/near';
import { startParts } from '../board/parts';
import { startSwipe } from '../board/swipe';
import { startSync } from '../board/sync';
import { startViewer } from '../board/viewer';
import { startZoom } from '../board/zoom';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'board', () => {
  startViewer();
  startZoom();
  startSwipe();
  startClaim();
  startModal();
  startCancel();
  startCrew();
  startGive();
  startFinish();
  startInspectUpload();
  startInspectPhotos();
  startNear();
  startParts();
  startSync();
  startLive();
  startFresh();
});
