/** 태블릿 실측 양식의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { reloadIfOldFormReturns } from './back-to-old';
import { startClicks } from './form-clicks';
import { startEdits } from './form-edits';
import { autoSelect, startList } from './list';
import { startListSearch } from './list-search';
import { startSaving } from './leave';
import { offerAlimtalkReason, publishAgainWhenReady } from './send';
import { enterScreen } from './state';

function start(root: HTMLElement): void {
  // 화면을 떠나면 문서에 단 것을 거둔다. 남아 있으면 다시 왔을 때 저장과 알림톡이 두 번 나간다.
  const leaving = new AbortController();
  stopWhenRemoved(root, [() => leaving.abort()]);

  enterScreen(root);
  offerAlimtalkReason();
  publishAgainWhenReady();
  startEdits(leaving.signal);
  startClicks(leaving.signal);
  startSaving();
  reloadIfOldFormReturns(leaving.signal);
  startList(leaving.signal);
  startListSearch(leaving.signal);
  autoSelect();
}

startScreen('.foms-tablet-measure-split', '__FOMS_TABLET_MEASURE_BOUND', start);
