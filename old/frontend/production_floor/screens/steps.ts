/** 남은 공정 탭의 줄과 판. 화면이 보이자마자 줄을 누를 수 있게 다른 스크립트보다 먼저 싣는다. */

import { startStepPanes } from '../home/step-pane';
import { startSteps } from '../home/steps';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'steps', () => {
  startStepPanes();
  startSteps();
});
