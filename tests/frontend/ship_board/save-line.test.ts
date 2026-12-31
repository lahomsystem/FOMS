/** 새 출고 화면에서 한 사람이 같은 주문을 이어서 저장해도 거절되지 않는다. 옛 화면과 같은 일을 시킨다. */
import { startBoard } from '../../../frontend/ship_board/board/screen';
import { startItemLoad } from '../../../frontend/ship_board/item-load/pick';
import { startItemWorkers } from '../../../frontend/ship_board/item-workers/pick';
import { saveInLine } from '../../../frontend/ship_board/lib/save-line';
import { startPhoneSheet } from '../../../frontend/ship_board/phone/sheet';
import { startSideSheet } from '../../../frontend/ship_board/side-sheet/sheet';
import { startNameBoard } from '../../../frontend/ship_board/tablet/name-board';
import { dropBoard } from '../../../frontend/ship_board/tablet/name-panel';
import { savesInARow } from '../shipment/same-order';

savesInARow({
  start: (root) => {
    dropBoard(); // 앞 시험이 열어 둔 이름판
    for (const turnOn of [startBoard, startItemLoad, startItemWorkers, startNameBoard, startSideSheet, startPhoneSheet]) turnOn(root);
  },
  line: () => saveInLine,
});
