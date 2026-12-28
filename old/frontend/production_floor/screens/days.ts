/** 날짜 탭의 띠. 화면이 보이자마자 날을 누를 수 있게 다른 스크립트보다 먼저 싣는다. */

import { startDays } from '../home/days';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'days', startDays);
