/** 전달 창의 비교 칸을 시작하고, 전달 창 스크립트가 부르는 이름을 내놓는다. 문서마다 한 번만 돈다. */
import { ask, offer } from '../../shell/hub';
import { attach, links, picked, sheetTargets, targets } from './outcome';
import { active, check, latestPlan, sendPlan, startCompare } from './panel';

const NAME = 'FomsTransferCompare';

if (ask('FomsFixPicks')) {
  // 바꿀 도면을 작은 단추로 고르던 옛 스크립트가 남은 탭이다. 둘이 함께 돌면 서로 막으므로, 화면을 새로 읽어 걷어 낸다.
  window.location.reload();
} else if (!(NAME in window)) {
  startCompare();
  offer(NAME, { active, attach, check, latestPlan, links, picked, sendPlan, sheetTargets, targets }, { forOldScripts: true });
}
