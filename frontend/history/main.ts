/** 과거 이력 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { startPhone } from './phone';
import { bindArrows } from './row-arrows';

startScreen('.erp-history-mobile-shell', '__FOMS_HISTORY_BODY_BOUND', (root) => {
  bindArrows(root);
  startPhone(root);
});
