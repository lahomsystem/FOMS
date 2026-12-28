/** 작업 시트의 되돌리기 · 완료 창. 작업 시트 스크립트 뒤에 싣는다. */

import { sheetRoot } from '../lib/sheet-root';
import { startOnce } from '../lib/start';
import { startSheetRework } from '../sheet/rework';

startOnce(sheetRoot, 'sheet-rework', '__FOMS_SHEET_REWORK', startSheetRework);
