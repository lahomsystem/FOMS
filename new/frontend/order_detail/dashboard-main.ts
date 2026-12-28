/** 대시보드에서 주문을 눌러 여는 상세 창의 시작 파일. 대시보드에 처음 들어올 때 문서에 한 번만 실린다. */
import { startDashboardAttachments } from './panel/attachments';
import { startDashboardCore } from './panel/core';
import { startDashboardDrawing } from './panel/drawing';
import { startDashboardGateway } from './panel/gateway';
import { startDashboardDetail } from './panel/start';

startDashboardCore();
startDashboardGateway();
startDashboardAttachments();
startDashboardDrawing();
startDashboardDetail();
