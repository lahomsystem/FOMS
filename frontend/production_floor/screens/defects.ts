/** 불량 탭의 [처리했어요] · [처리 취소] 와 사진 크게 보기. */

import { startDefects } from '../defects/defects';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'defects', startDefects);
