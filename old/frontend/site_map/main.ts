/** 주문 위치 지도의 시작 파일. */
import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { state } from './kakao/state';
import { startAddressEdit } from './page/address-edit';
import { loadManagerNames, openFirstMap, startControls } from './page/controls';
import { fillFilters } from './page/filters';
import { closeOrderDetail, loadOrderDetail } from './page/order-detail';
import { selectOrder, startOrderList } from './page/order-list';
import { openDetail, startPhoneSheet } from './phone-sheet/sheet';
import { startUrgentAlerts } from './urgent-bridge';

function start(root: HTMLElement): void {
  const leaving = new AbortController();
  stopWhenRemoved(root, [() => leaving.abort()]);

  fillFilters();
  void loadManagerNames();
  // ESC 는 단 차례대로 듣는다. 아래 창보다 늦게 달면 ESC 한 번에 상세와 지도가 함께 닫힌다.
  startControls(root, leaving.signal);
  startOrderList(root, leaving.signal);
  startAddressEdit(leaving.signal);
  startPhoneSheet({ loadOrderDetail, closeOrderDetail, selectOrder }, leaving.signal);
  state.openDetail = openDetail;
  startUrgentAlerts(leaving.signal);
  openFirstMap();
}

startScreen('.site-map-page', 'FomsMapMobileSheet', start);
