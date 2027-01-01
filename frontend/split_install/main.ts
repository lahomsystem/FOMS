/** 접어 둔 도면과 사진을 펴는 단추. 화면이 조각만 갈아 끼워도 문서마다 한 번만 듣는다. */
import { startFolds } from './folds';

const STARTED = 'splitInstallFolds';

if (!document.documentElement.dataset[STARTED]) {
  document.documentElement.dataset[STARTED] = '1';
  startFolds();
}
