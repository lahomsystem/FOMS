/** 출고팀이 휴무 신청을 처리하는 창의 시작 파일. 문서마다 한 번만 돈다. */
import { offer, oldScriptRan } from '../shell/hub';
import { startAdminDayoff } from './admin/start';

const OLD_SCRIPT = '__FOMS_DAYOFF_ADMIN_BOUND';

if (oldScriptRan(OLD_SCRIPT)) {
  // 옛 스크립트가 남은 탭에서는 누름 하나에 두 번 일하므로, 화면을 새로 읽어 옛 스크립트를 걷어 낸다.
  window.location.reload();
} else {
  // 이 탭에 옛 스크립트가 나중에 실려도 이 표시를 보고 스스로 멈춘다.
  offer(OLD_SCRIPT, true, { forOldScripts: true });
  startAdminDayoff();
}
