/** 주문 표에서 쓰는 기능을 옛 화면과 같은 차례로 켠다. */
import { startBulkAction } from './bulk-action';
import { startColumnFilter } from './column-filter';
import { startColumnWidth } from './column-width';
import { listenForLongText, startLongText } from './long-text';
import { listenOnce } from './once';
import { startPhones } from './phone';
import { listenForCheckboxes, startRowSelect } from './row-select';

/** 화면을 갈아 끼울 때마다 부른다. 문서에 거는 듣기는 그 가운데 처음에만 건다. */
export function startListTools(): void {
  startPhones();
  startBulkAction();
  startColumnFilter();
  startColumnWidth();
  startRowSelect();
  startLongText();
  listenOnce(() => {
    listenForLongText();
    listenForCheckboxes();
  });
}
