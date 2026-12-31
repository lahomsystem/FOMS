/** 도면 카드의 제품 이름을 누르면 제품을 고르는 창을 연다. 문서마다 한 번만 돈다. */
import { startOnce } from '../customer/dom';
import { startItemPick } from './dialog';

startOnce('__FOMS_DRAWING_ITEM_PICK_BOUND', startItemPick);
