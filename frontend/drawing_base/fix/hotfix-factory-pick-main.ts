/** 바로 반영할 도면마다 공장 고르기. 문서마다 한 번만 돈다. 작업실과 마법사의 옛 스크립트도 이 이름으로 부른다. */
import { offer } from '../../shell/hub';
import { collect, renderFiles, startFactoryPick, wizardPicks, wizardSent } from './hotfix-factory-pick';

const NAME = 'FomsHotfixFactory';

if (!(NAME in window)) {
  startFactoryPick();
  offer(NAME, { collect, wizardPicks, wizardSent, renderFiles }, { forOldScripts: true });
}
