/**
 * 고친 도면을 보내는 전달 창을 시작하고, 작업실 상세가 부르는 이름을 내놓는다. 문서마다 한 번만 돈다.
 *
 * 옛 스크립트가 남은 탭에서는 그것이 새 화면의 창도 맡으므로 여기서는 쉰다.
 */
import { offer } from '../../shell/hub';
import { active, attachPicks, check, confirmSend, picked, refresh, sendTransfer, startTransferFix } from './transfer-fix';

if (!('FomsWorkbenchFix' in window)) {
  startTransferFix();
  offer('FomsWorkbenchFix', { active, check, confirmSend, attachPicks, picked, send: sendTransfer, refresh }, { forOldScripts: true });
}
