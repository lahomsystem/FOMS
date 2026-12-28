/** 도면 장마다 공장을 고르는 칸을 시작한다. */
import { startSheetFactory } from './sheet-factory';
import { startOnce } from './start-once';

startOnce('__DW_SHEET_FACTORY_BOUND', startSheetFactory);
