/** 작업 시트 화면에서 누가 열어도 도는 것. 공정 칸을 누르면 부품 쪽 확인 창을 거치므로 부품을 가장 먼저 시작한다. */

import { startLang } from '../common/lang';
import { startRowReturn } from '../common/row-return';
import { startStylusTap } from '../common/stylus-tap';
import { sheetRoot } from '../lib/sheet-root';
import { startOnce } from '../lib/start';
import { startSheetSwipe } from '../sheet-more/swipe';
import { startSheetPage } from '../sheet-page/sheet-page';
import { startSheetParts } from '../sheet/parts';

startOnce(sheetRoot, 'sheet', 'FomsProductionSheetPage', () => {
  startSheetParts();
  startSheetPage();
  startRowReturn();
  startLang();
  startStylusTap();
  startSheetSwipe();
});
