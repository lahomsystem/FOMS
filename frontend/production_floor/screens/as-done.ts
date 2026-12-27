/** 날짜 탭의 [AS 생산 완료]. */

import { startAsDone } from '../actions/as-done';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'as-done', startAsDone);
