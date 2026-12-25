/** AS 기사 휴대폰 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { startBoard } from './board';
import { bindDetail } from './detail';
import { bindVerdict } from './verdict';

function start(root: HTMLElement): void {
  if (!startBoard(root)) return;
  bindDetail(root);
  bindVerdict(root);
}

startScreen('.erp-as-installer', 'FomsAsInstaller', start);
