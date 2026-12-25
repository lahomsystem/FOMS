/** 관리자 공지 화면들의 시작 파일. */
import { startScreen } from '../../shell/start';
import { startForm } from './form';
import { startList } from './list';
import { startStatus } from './status';

// 옛 스크립트가 한 문서에서 함께 도는 일은 없다. 관리자 화면은 갈아 끼우지 않고 문서를 새로 연다. 그래서 둘째 칸이 비었다.
startScreen('[data-notice-list]', '', startList);
startScreen('[data-notice-status]', '', startStatus);
startScreen('[data-notice-form]', '', startForm);
