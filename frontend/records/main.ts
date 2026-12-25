/** 기록 보기 네 화면의 시작 파일. 열린 화면의 것만 움직인다. */
import { startScreen } from '../shell/start';
import { startChanges } from './changes/list';
import { startReasons } from './reasons';
import { startColumns } from './table-columns';

/** 옛 변경 로그 화면이 window 에 남기는 이름. */
const OLD_SCRIPT = 'loadMyEvents';

startScreen('table[data-foms-resizable-table]', OLD_SCRIPT, (table) => { startColumns(table as HTMLTableElement); });
startScreen('#events-container', OLD_SCRIPT, startChanges);
startScreen('#change-reason-stats', OLD_SCRIPT, startReasons);
