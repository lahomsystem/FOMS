/** 제품 취소 창과 도면 한 장 빼기 창. 문서마다 한 번만 돈다. */
import { startOnce } from '../customer/dom';
import { offerIntercept } from './confirmed-item';
import { startItemCancel } from './item-cancel';
import { startRemoveOne } from './remove-one';

startOnce('__FOMS_DRAWING_ITEM_CANCEL_BOUND', () => {
  startItemCancel();
  offerIntercept();
});
startOnce('__FOMS_DRAWING_REMOVE_ONE_BOUND', startRemoveOne);
