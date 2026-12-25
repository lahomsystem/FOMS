/** AS 화면을 켠다. 이 스크립트는 화면이 열릴 때마다 처음부터 다시 돈다. */
import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { offerAttachmentOrder } from './attachment-order';
import { offerGalleryActions } from './attachments';
import { wireCameraBar } from './camera-bar';
import { listenCancel } from './cancel';
import { listenCloseNoVisit } from './close-no-visit';
import { listenColumns } from './columns';
import { bindAsDateAndWorkerInputs } from './date-inputs';
import { listenToEvents } from './events';
import { offerFinishAsk } from './finish-ask';
import { highlightTimelineStatic } from './highlight';
import { loadConstructionWorkerOptions } from './installers';
import { scrollToFocusedOrder, wireTimelineHint } from './list-load';
import { stops } from './listen';
import { watchPcTable } from './pc-table';
import { offerPushConfirm } from './push-confirm';
import { listenTabletCompare } from './tablet-compare';

startScreen('.erp-as-dashboard', '__fomsAsDashboardAbortController', (root) => {
  scrollToFocusedOrder();
  wireTimelineHint();
  highlightTimelineStatic(document);
  offerGalleryActions();
  offerPushConfirm();
  offerFinishAsk();
  listenToEvents();
  listenCancel();
  listenCloseNoVisit();
  listenColumns();
  watchPcTable();
  offerAttachmentOrder();
  wireCameraBar();
  listenTabletCompare();
  bindAsDateAndWorkerInputs(document);
  loadConstructionWorkerOptions().catch(() => undefined);
  stopWhenRemoved(root, stops);
});
