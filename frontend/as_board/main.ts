/** AS 화면을 켠다. 이 스크립트는 화면이 열릴 때마다 처음부터 다시 돈다. */
import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { offerGalleryActions } from './attachments';
import { bindAsDateAndWorkerInputs } from './date-inputs';
import { listenToEvents } from './events';
import { highlightTimelineStatic } from './highlight';
import { loadConstructionWorkerOptions } from './installers';
import { scrollToFocusedOrder, wireTimelineHint } from './list-load';
import { stops } from './listen';
import { watchPcTable } from './pc-table';

startScreen('.erp-as-dashboard', '__fomsAsDashboardAbortController', (root) => {
  scrollToFocusedOrder();
  wireTimelineHint();
  highlightTimelineStatic(document);
  offerGalleryActions();
  listenToEvents();
  watchPcTable();
  bindAsDateAndWorkerInputs(document);
  loadConstructionWorkerOptions().catch(() => undefined);
  stopWhenRemoved(root, stops);
});
