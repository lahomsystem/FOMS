/** 작업실 상세를 시작한다. 셸이 화면을 갈아 끼울 때마다 처음부터 다시 돈다. */
import { startScreen } from '../../shell/start';
import { CONFIG } from './page';
import { startDetail } from './screen';

startScreen(CONFIG, 'toggleDrawingTargetCard', startDetail);
