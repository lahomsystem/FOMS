/** 시공 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { bindCompleteGate } from './gate/sheet';
import { bindPcList } from './pc/list';
import { bindPhoneHome } from './phone/home';
import { bindAsDone } from './site/as-done';
import { bindAsLeft } from './site/as-left';
import { bindTabletWork } from './tablet/work';
import { bindUndo } from './undo';
import { bindPcWork } from './work/actions';

function start(root: HTMLElement): void {
  bindCompleteGate(root);
  bindPhoneHome(root);
  bindAsDone(root);
  bindAsLeft(root);
  bindTabletWork(root);
  bindUndo(root);
  bindPcList(root);
  bindPcWork(root);
}

startScreen('.erp-construction-dashboard', '__FOMS_FLD_HOME_BOUND', start);
