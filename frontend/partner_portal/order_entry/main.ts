/** 협력사가 새 주문을 넣는 화면. */
import { initItems } from '../items/items';
import { bindOptions } from '../items/options';
import { bindRail } from '../items/rail';
import { need } from '../statement/dom';
import { bindPhotos } from '../upload/photos';
import { bindFields } from './fields';
import { bindSave } from './save';

const form = document.querySelector<HTMLFormElement>('#ppNewOrder');
if (form) {
  // 옵션이 저장을 먼저 가로채야 빠뜨린 옵션을 묻고, 품목이 먼저 서야 왼쪽 목록이 그것을 그린다.
  bindOptions();
  initItems(need(form, '[data-pp-items]'), form.querySelectorAll('[data-pp-add-item]'));
  bindRail();
  bindPhotos();
  bindFields();
  bindSave(form);
}
