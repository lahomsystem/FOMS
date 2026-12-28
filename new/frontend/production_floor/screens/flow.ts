/** 탭 숫자와 '내 공정' 거르기. 도면 카드 판이 있으면 판 뒤에 싣는다. */

import { startFlow } from '../flow/flow';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'flow', startFlow);
