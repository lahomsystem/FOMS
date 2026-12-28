/** 남은 공정 탭 옆 판에 붙는 작업 시트. */

import { root } from '../lib/home';
import { startHome } from '../lib/start';
import { startSheetPage } from '../sheet-page/sheet-page';

startHome(root, 'sheet-page', startSheetPage);
