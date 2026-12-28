/** 출고 설정 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../shell/start';
import { startSetup } from './setup';

// 옛 스크립트는 화면 요소에만 듣고 창에 이름을 남기지 않는다. 옛 화면을 보던 탭도 새로 읽을 까닭이 없어 이름을 비워 둔다.
startScreen('[data-settings-version]', '', startSetup);
