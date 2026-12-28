/** 실측 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { startColumns } from './board/columns';
import { startDashboard } from './board/dashboard';
import { initMeasurementMobile } from './board/focus-card';
import { startPeriod } from './board/period';
import { startPhotoViewer } from './board/photo-viewer';
import { startSalesDelivery } from './board/sales-delivery';
import { initMeasurementImageExport } from './export/run';
import { startGlance } from './glance/start';

function start(root: HTMLElement): void {
  const leaving = new AbortController();
  stopWhenRemoved(root, [() => leaving.abort()]);

  startDashboard(root, leaving.signal);
  initMeasurementMobile();
  startColumns(leaving.signal);
  initMeasurementImageExport();
  startGlance(leaving.signal);
  startSalesDelivery(leaving.signal);
  startPhotoViewer(root);
  startPeriod(root);
}

startScreen('.erp-measurement-dashboard', '__FOMS_MEAS_DASHBOARD_BOUND', start);
