/** 재시공 카드의 단추를 시작한다. */
import { startRemake } from './remake';
import { startOnce } from './start-once';

startOnce('__DW_REMAKE_BOUND', startRemake);
