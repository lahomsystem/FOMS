/** 관리자 공지 화면들의 시작 파일. */
import { startScreen } from '../../shell/start';
import { startList } from './list';
import { startStatus } from './status';

// 옛 스크립트는 window 에 이름을 남기지 않아 둘째 칸이 비었다. 화면마다 문서를 새로 열므로 옛 스크립트와 한 문서에서 만나지도 않는다.
startScreen('[data-notice-list]', '', startList);
startScreen('[data-notice-status]', '', startStatus);
