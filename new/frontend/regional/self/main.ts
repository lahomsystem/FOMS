/** 자가실측 주문판의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { stopWhenRemoved } from '../../shell/screen';
import { startScreen } from '../../shell/start';
import { startBlueprintButtons } from '../blueprint-buttons';
import { startDateEdits } from '../date-edit';
import { startFilters } from '../filter-others';
import { startHighlight } from '../highlight';
import { startOrderButtons } from '../order-buttons';
import { startAutoSaves } from './auto-save';
import { startSelfInlineEdits } from './inline-edit';
import { startMemoToggles } from './memo-toggle';
import { startSelfChecks } from './status-check';

function start(root: HTMLElement): void {
  // 화면을 떠나면 문서에 단 것을 모두 거둔다. 남아 있으면 다시 왔을 때 완료 요청이 두 번 나간다.
  const leaving = new AbortController();
  stopWhenRemoved(root, [() => leaving.abort()]);

  startHighlight(root.dataset.searchQuery ?? '');
  startSelfChecks();
  startAutoSaves();
  // 이 화면에는 상차일 칸이 없어 오늘 날짜를 쓰지 않는다.
  startDateEdits('', leaving.signal);
  startSelfInlineEdits();
  // 글을 칸에 맞춘 뒤에 접어야 접힌 채로 남는다.
  startMemoToggles();
  // 거르는 단추는 없고 완료 묶음을 접는 단추만 있다.
  startFilters(root);
  startBlueprintButtons(root);
  startOrderButtons(leaving.signal);
}

startScreen('.self-measurement-dashboard', 'toggleMemoVisibility', start);
