/** 부품 카드와 크게 보기에서 여는 [도면 수정 요청] 창. 요청할 수 있는 사람에게만 싣는다. */

import { root } from '../lib/home';
import { startHome } from '../lib/start';
import { startRequest } from '../pen/request';

startHome(root, 'request', startRequest);
