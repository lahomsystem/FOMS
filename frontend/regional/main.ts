/** 지방 주문판의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { openBlueprint } from '../shell/bridges/blueprint';
import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { startDateEdits } from './date-edit';
import { startFilters } from './filter-others';
import { startHighlight } from './highlight';
import { startInlineEdits } from './inline-edit';
import { initJumpbar } from './jumpbar';
import { startMemos } from './memo';
import { startOrderButtons } from './order-buttons';
import { init as startPhoneCards } from './phone-cards';
import { applyShippingDateColors } from './row-colors';
import { startShareStatus } from './share-status';
import { initRegionalShippingExport } from './shipping-image';
import { startStatusChecks } from './status-check';

interface Board {
  searchQuery?: string;
  today?: string;
}

function startBlueprintButtons(root: HTMLElement): void {
  root.addEventListener('click', ({ target }) => {
    if (!(target instanceof Element)) return;
    const orderId = target.closest<HTMLElement>('[data-regional-blueprint]')?.dataset.regionalBlueprint;
    if (orderId) openBlueprint(Number(orderId));
  });
}

const utils = (window as Window & { ERPUtils?: { safeJsonParse(raw: string | undefined, fallback: Board): Board } }).ERPUtils;

function start(root: HTMLElement): void {
  const board: Board = utils?.safeJsonParse(root.dataset.board, {}) ?? {};
  // 화면을 떠나면 문서에 단 것을 모두 거둔다. 남아 있으면 다시 왔을 때 알림톡이 두 번 나간다.
  const leaving = new AbortController();
  stopWhenRemoved(root, [() => leaving.abort()]);

  initRegionalShippingExport();
  startShareStatus(leaving.signal);
  initJumpbar(leaving.signal);
  // 폰에서는 접힌 칸의 메모 높이를 재지 않도록 카드를 메모보다 먼저 만든다.
  startPhoneCards(leaving.signal);
  startHighlight(board.searchQuery ?? '');
  startStatusChecks();
  startMemos();
  startDateEdits(board.today ?? '', leaving.signal);
  applyShippingDateColors();
  startInlineEdits(leaving.signal);
  startFilters(root);
  startBlueprintButtons(root);
  startOrderButtons(leaving.signal);
}

startScreen('.regional-dashboard', 'FomsRegional', start);
