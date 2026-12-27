/** 도면 장의 공장 옮기기. 문서마다 한 번만 내놓는다. 작업실과 마법사의 옛 스크립트도 이 이름으로 부른다. */
import { offer } from '../../shell/hub';
import { confirmMove, label, move, post, showBlocked } from './sheet-factory';

const NAME = 'FomsSheetFactory';

if (!(NAME in window)) offer(NAME, { label, post, move, confirmMove, showBlocked }, { forOldScripts: true });
