/** 공장 요청의 단추를 시작한다. */
import { startFactoryRequest } from './factory-request';
import { startOnce } from './start-once';

startOnce('__DW_FACTORY_REQUEST_BOUND', startFactoryRequest);
