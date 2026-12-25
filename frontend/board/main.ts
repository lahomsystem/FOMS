/** 현황판의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { bindBulkSelect } from './bulk-select/start';
import { bindFilters } from './desk/filters';
import { bindWindows } from './desk/windows';

/** 옛 화면은 태그에 바로 적은 움직임이라 화면과 함께 사라진다. 탭에 남아 겹칠 옛 스크립트가 없다. */
const NO_OLD_SCRIPT = '';

startScreen('.erp-dashboard-orders', NO_OLD_SCRIPT, (root) => {
  bindFilters(root);
  bindWindows(root);
  bindBulkSelect(root);
});
