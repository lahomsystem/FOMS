/** 부재중 전화를 적고 거르는 시작 파일. 대시보드가 문서마다 한 번만 싣는다. */
import { startCallFilter } from './mobile/call-filter';
import { startCallLog } from './mobile/call-log';

startCallLog();
startCallFilter();
