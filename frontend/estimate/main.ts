/** 견적 계산기의 시작 파일. 듣기를 다는 차례가 곧 눌렀을 때 움직이는 차례라 순서를 바꾸지 않는다. */
import { startScreen } from '../shell/start';
import { stopHearingWithout } from './base/leaving';
import { ensureBaseRows, startBaseRows } from './form/base-rows';
import { startNotes } from './form/notes';
import { startAddOptionButton } from './form/option-rows';
import { loadProducts } from './form/products';
import { startAddButton } from './list/add';
import { startListEvents } from './list/events';
import { renderEstimatesList } from './list/render';
import { startAmountInputs } from './money/amount-input';
import { startCouponAndShipping } from './money/coupon-shipping';
import { isUnitPriceMetaVisible, setUnitPriceMetaVisible } from './money/unit-price-view';
import { startEmbedded } from './page/embedded';
import { startLayoutSync, startUnsavedGuard } from './page/layout';
import { startPhone } from './phone/phone';
import { startCategoryPicker } from './picker/category';
import { startMultiAdd } from './picker/multi-add';
import { startFromUrl } from './saved/from-url';
import { startSaveButton } from './saved/save';
import { loadSidebarEstimates, startSidebar } from './saved/sidebar';
import { startTablet } from './tablet/tablet';

function startUnitPriceSwitch(): void {
  const toggle = document.querySelector<HTMLInputElement>('#wdUnitPriceMetaToggle');
  if (!toggle) return;
  toggle.checked = isUnitPriceMetaVisible();
  toggle.addEventListener('change', () => {
    setUnitPriceMetaVisible(toggle.checked);
    renderEstimatesList();
    void loadSidebarEstimates();
  });
}

function startCalculator(root: HTMLElement): void {
  stopHearingWithout(root);
  startAmountInputs();
  startCategoryPicker();
  startMultiAdd();
  // 태블릿 · 휴대폰 옷은 첫 줄이 생기기 전에 입힌다. 처음 보이는 개수가 이 차례로 정해진다.
  startTablet();
  if (root.classList.contains('wdcalculator-container--embedded')) startEmbedded();
  else startPhone();
  startUnsavedGuard();
  startLayoutSync();
  startBaseRows();
  startAddOptionButton();
  startCouponAndShipping();
  startNotes();
  void loadProducts();
  startAddButton();
  startListEvents();
  startSaveButton();
  startSidebar();
  startFromUrl();
  ensureBaseRows();
  startUnitPriceSwitch();
}

startScreen('.wdcalculator-container', '', startCalculator);
