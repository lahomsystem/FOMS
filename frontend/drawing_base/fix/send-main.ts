/** 고친 도면을 보내기 전에 묻고 보내는 함수를 옛 스크립트에 내놓는다. */
import { offer } from '../../shell/hub';
import { ackOf, ask, gate, HOTFIX_TEXT, noAck, NOTE_MSG, PICK_MSG, post, preview, setChanged } from './send';

const fixSend = { NOTE_MSG, PICK_MSG, HOTFIX_TEXT, preview, setChanged, ask, ackOf, noAck, gate, post };

declare global {
  interface Window {
    FomsFixSend?: typeof fixSend;
  }
}

if (!window.FomsFixSend) offer('FomsFixSend', fixSend, { forOldScripts: true });
