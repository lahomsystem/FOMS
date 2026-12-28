/** 불량 알리기 창. 첫 화면의 남은 공정 탭과 작업 시트가 함께 쓴다. */

import { startDefectReport } from '../actions/defect-report';
import { startOnce } from '../lib/start';

startOnce(document.querySelector('[data-foms-defect-report]'), 'defect-report', '__FOMS_PROD_HOME', startDefectReport);
