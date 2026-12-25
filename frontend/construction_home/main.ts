/** 시공 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { bindThumbs } from './gate/thumbs';

function start(root: HTMLElement): void {
  bindThumbs(root);
}

startScreen('.erp-construction-dashboard', '__FOMS_FLD_HOME_BOUND', start);
