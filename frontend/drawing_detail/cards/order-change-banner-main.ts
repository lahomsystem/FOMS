/** 주문 변경 확인을 시작한다. */
import { startOrderChange } from './order-change-banner';
import { startOnce } from './start-once';

startOnce('__FOMS_DW_ORDER_CHANGE_BOUND', startOrderChange);
