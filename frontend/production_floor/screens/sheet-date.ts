/** 작업 시트의 날짜마다 하는 [제작 완료]. 작업 시트 스크립트 뒤에 싣는다. */

import { sheetRoot } from '../lib/sheet-root';
import { startOnce } from '../lib/start';
import { startSheetDate } from '../sheet-more/date';

startOnce(sheetRoot, 'sheet-date', 'FomsProductionSheetPage', startSheetDate);
