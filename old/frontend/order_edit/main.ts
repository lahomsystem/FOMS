/**
 * 주문 고치기와 새 주문이 함께 쓰는 주문서의 시작 파일.
 *
 * 다른 화면에 주문서를 끼워 넣으면 이 묶음이 다시 돈다. 저장하는 중인지, 어느 주문인지 같은 값은 처음 돈 것이 갖고 있어서,
 * 다시 돌 때는 처음 것을 불러 새 주문서에 붙인다.
 */
import { ask, offer } from '../shell/hub';
import { startOrderCohort } from './autosave/cohort';
import { startInlineEdit } from './autosave/inline';
import { startOrderAutosave } from './autosave/start';
import { startEstimateColumns } from './estimate/columns';
import { startEstimatePreview } from './estimate/preview';
import { startEstimateStamp } from './estimate/stamp';
import { startDateMulti } from './fields/date-multi';
import { startDiscountItems } from './fields/discounts';
import { startNameChips } from './fields/name-chips';
import { startSendTrace } from './fields/send-trace';
import { startSpecCalc } from './items/calc';
import { startItemsMaster } from './items/master';
import { startSpecPicker } from './items/pick-many';
import { startWdcSplit } from './items/wdc-split';
import { startBlueprintTab } from './page/blueprint-tab';
import { startPaymentButtons } from './page/payment-buttons';
import { startPlainOrder } from './page/plain-order';
import { startMatchedEstimates } from './page/matched-estimates';
import { startEstimateSearch } from './page/estimate-search';
import { startOpenTab } from './page/open-tab';
import { startBlueprint } from './page/blueprint';
import { startAsDrawing } from './panels/as-drawing';
import { startAsReceiveDraft } from './panels/as-receive-draft';
import { startAsRounds } from './panels/as-rounds';
import { startConstructionDone } from './panels/construction-done';
import { startConstructionOnly } from './panels/construction-only';
import { startMeasureDone } from './panels/measure-done';
import { startPushConfirm } from './panels/push-confirm';
import { startSameCustomer } from './panels/same-customer';
import { startPageValues } from './shared/page-values';
import { startErpOrderShared } from './shared/start';

const MOUNT = 'order-edit-mount';

/** 여럿이 같은 이름을 내놓고 화면이 다 실렸을 때 할 일을 거는 차례가 있어, 부르는 차례를 바꾸면 안 된다. */
function mountOrderSheet(): void {
  startPlainOrder();
  startMatchedEstimates();
  startEstimateSearch();
  startOpenTab();
  startBlueprint();
  startPageValues();
  startOrderCohort();
  startPushConfirm();
  startSendTrace();
  startDiscountItems();
  startNameChips();
  startAsReceiveDraft();
  startDateMulti();
  startAsRounds();
  startErpOrderShared();
  startSameCustomer();
  startAsDrawing();
  startConstructionOnly();
  startMeasureDone();
  startConstructionDone();
  startItemsMaster();
  startOrderAutosave();
  startWdcSplit();
  if (ask<boolean>('ERP_SPEC_PICKER_ENABLED')) {
    startSpecPicker();
    startSpecCalc();
  }
  startInlineEdit();
  startEstimatePreview();
  startEstimateColumns();
}

const again = ask<() => void>(MOUNT);
if (!again) {
  offer(MOUNT, mountOrderSheet);
  startEstimateStamp();
  startBlueprintTab();
  startPaymentButtons();
}
(again ?? mountOrderSheet)();
