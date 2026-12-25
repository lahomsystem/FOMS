/** 남은 공정 탭에서 공정을 끝낼 때 묻는 확인 창. 작업 시트와 같은 창이다. */

import { root } from '../lib/home';
import { startHome } from '../lib/start';
import { startSheetParts } from '../sheet/parts';

startHome(root, 'step-confirm', startSheetParts);
