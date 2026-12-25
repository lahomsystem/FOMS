/** 도면 수정 요청 창의 큰 그림. 요청 창과 펜 기록 단추 뒤에 싣는다. */

import { startRequestImage } from '../actions/rq-image';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'request-image', startRequestImage);
