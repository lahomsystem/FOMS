/** 옛 출고 화면에서 한 사람이 같은 주문을 이어서 저장해도 409 로 거절되지 않는다. 남이 먼저 저장했을 때의 거절은 그대로다. */
import pcSheet from '../../../static/js/shipment/pc-ship-sheet.js?raw';
import phoneSheet from '../../../static/js/shipment/phone-ship-sheet.js?raw';
import itemLoadBoth from '../../../static/js/shipment/ship-item-load-both.js?raw';
import itemLoad from '../../../static/js/shipment/ship-item-load.js?raw';
import itemWorkers from '../../../static/js/shipment/ship-item-workers.js?raw';
import saveLine from '../../../static/js/shipment/ship-save-line.js?raw';
import dashboard from '../../../static/js/shipment/shipment-dashboard.js?raw';
import nameBoardSeparate from '../../../static/js/shipment/tablet-ship-assign-sep.js?raw';
import nameBoard from '../../../static/js/shipment/tablet-ship-assign.js?raw';
import type { Line } from './same-order';
import { savesInARow } from './same-order';

const SCRIPTS = [dashboard, itemLoad, itemLoadBoth, nameBoardSeparate, itemWorkers, nameBoard, pcSheet, phoneSheet];
const run = (scripts: string[]): void => { for (const script of scripts) new Function(script).call(window); };

savesInARow({
  start: () => run([saveLine, ...SCRIPTS]),
  startWithoutHelper: () => run(SCRIPTS),
  line: () => (window as unknown as { FomsShipSaves: { line: Line } }).FomsShipSaves.line,
});
