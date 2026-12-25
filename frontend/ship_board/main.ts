/** 출고 일정판의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { startAsNote } from './as-note/note';
import { startColumns } from './board/columns';
import { startFocusMark } from './board/focus-mark';
import { startBoard } from './board/screen';
import { startChangeAlert } from './change-alert/alert';
import { startImageExport } from './image-export/export';
import { startItemLoad } from './item-load/pick';
import { startItemWorkers } from './item-workers/pick';
import { startPartnerBoard } from './partner-board/board';
import { startPhoneSheet } from './phone/sheet';
import { startRecommendations } from './recommend/window';
import { startSideSheet } from './side-sheet/sheet';
import { startDateBar } from './tablet/date-bar';
import { startExpand } from './tablet/expand';
import { startNameBoard } from './tablet/name-board';
import { startPartnerDrop } from './tablet/partner-drop';
import { startRowDrawer } from './tablet/row-drawer';
import { startSpareStrip } from './tablet/spare-strip';

/** 켜는 차례. 같은 누름을 여러 조각이 듣고, 먼저 켠 조각이 먼저 받는다. */
export const PIECES = [
  startBoard,
  startRecommendations,
  startAsNote,
  startFocusMark,
  startChangeAlert,
  startImageExport,
  startColumns,
  startPartnerBoard,
  startItemLoad,
  startExpand,
  startPartnerDrop,
  startItemWorkers,
  startNameBoard,
  startSpareStrip,
  startDateBar,
  startRowDrawer,
  startSideSheet,
  startPhoneSheet,
];

function start(root: HTMLElement): void {
  for (const startPiece of PIECES) startPiece(root);
}

startScreen('.erp-dashboard-shipment', '__fomsShipmentEntryInstalled', start);
