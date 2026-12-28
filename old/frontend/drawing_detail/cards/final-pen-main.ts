/**
 * 확정 도면 펜을 시작한다. 문서마다 한 번만 돌고, 화면을 갈아 끼워도 새로 온 단추가 그대로 눌린다.
 *
 * 옛 스크립트가 남은 탭에서는 그것이 새 화면의 단추도 맡으므로 여기서는 쉰다.
 * 생산 펜의 손바닥 거르기는 지금 쓰는 중인지를 `FomsPen` 에 묻는다. 생산 펜이 먼저 실린 탭에서는 그 이름을 덮지 않는다.
 */
import { offer } from '../../shell/hub';
import { cancel, isEditing, isInking, start, startFinalPen } from './final-pen';

if (!('FomsDrawingFinalPen' in window)) {
  startFinalPen();
  offer('FomsDrawingFinalPen', { start, cancel }, { forOldScripts: true });
  if (!('FomsPen' in window)) {
    offer('FomsPen', { start: () => false, cancel, editing: isEditing, inking: isInking }, { forOldScripts: true });
  }
}
