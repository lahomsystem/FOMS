/** 시공자의 휴무 신청 창과 내 휴무 목록의 시작 파일. 문서마다 한 번만 돈다. */
import { offer, oldScriptRan } from '../shell/hub';
import { startWorkerDayoff } from './worker/start';

const OLD_SCRIPTS = ['__FOMS_DAYOFF_SHEET_BOUND', '__FOMS_DAYOFF_MINE_BOUND'];

if (OLD_SCRIPTS.some(oldScriptRan)) {
  // 옛 스크립트가 남은 탭에서는 단추 하나에 창이 두 개 열리므로, 화면을 새로 읽어 옛 스크립트를 걷어 낸다.
  window.location.reload();
} else {
  // 이 탭에 옛 스크립트가 나중에 실려도 이 표시를 보고 스스로 멈춘다.
  OLD_SCRIPTS.forEach((name) => offer(name, true, { forOldScripts: true }));
  startWorkerDayoff();
}
