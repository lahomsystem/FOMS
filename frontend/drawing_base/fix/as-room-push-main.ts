/** AS 도면을 도면방으로 보내는 함수를 옛 스크립트에 내놓는다. */
import { offer } from '../../shell/hub';
import { send } from './as-room-push';

declare global {
  interface Window {
    FomsAsRoomPush?: { send: typeof send };
  }
}

if (!window.FomsAsRoomPush) offer('FomsAsRoomPush', { send }, { forOldScripts: true });
