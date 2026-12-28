/**
 * 크게 보기에서 누구의 생산 기록을 볼지 고르는 이름 단추.
 * 펜 기록을 켠 곳에서만 싣는다. 이 묶음이 있으면 크게 보기가 이름 단추를 그리므로, 끈 곳에 실으면 화면이 달라진다.
 */

import { root } from '../lib/home';
import { startHome } from '../lib/start';
import { startOwners } from '../pen/owners';

startHome(root, 'pen-owners', startOwners);
