/** 태블릿을 눕혔을 때 내 공정 탭 옆에 뜨는 판. 줄을 누르면 판이 바뀌고, 판에서 공정을 완료한다. */

import { stopWhenRemoved } from '../../shell/screen';
import { openBigPhotos } from '../../shell/shared-scripts';
import { attr, safeJsonParse } from '../lib/dom';
import { root } from '../lib/home';
import { rememberStep } from './home-step';
import { finishPane, lockAfterSave, releaseLock } from './steps-finish';
import { followTab, keepAddress, pickRow, retryPane, rowHref, rowOf } from './steps-row';
import { keepShared, shared, type StepScreen } from './steps-shared';
import { cancelDone, clearUndo, say, showUndo } from './steps-undo';

function openPhotos(picture: Element): void {
  const photos = safeJsonParse<{ view_url?: string; filename?: string }[]>(attr(picture, 'data-foms-step-view'), []);
  if (photos.length) openBigPhotos(photos, 0);
}

/** 판의 [보류]는 작업 시트가 맡는다. 다시 받은 화면이 같은 주문을 고르게 주소만 맞춘다. */
function followPane(pane: Element, event: MouseEvent): void {
  const action = (event.target as Element).closest('[data-tablet-sheet-action]');
  if (action) keepAddress(rowHref(rowOf(attr(pane, 'data-foms-step-pane'))));
}

/** 누른 자리마다 할 일. 겹쳐 있으면 위의 것만 한다. */
const ACTIONS: readonly (readonly [selector: string, run: (node: HTMLElement, event: MouseEvent) => unknown])[] = [
  ['[data-foms-step-undo]', cancelDone],
  ['[data-foms-step-finish]', finishPane],
  ['[data-foms-step-view]', openPhotos],
  ['[data-foms-step-retry]', retryPane],
  ['[data-foms-home-steptab]', followTab],
  ['[data-foms-step-pane]', followPane],
  ['[data-foms-home-qrow]', pickRow],
];

function onClick(event: MouseEvent): void {
  for (const [selector, run] of ACTIONS) {
    const node = (event.target as Element).closest<HTMLElement>(selector);
    if (!node) continue;
    run(node, event);
    return;
  }
}

/** 주소로 연 주문의 공정이 지난번에 본 공정보다 먼저다. 첫 탭을 여는 `startHomeActions` 보다 먼저 부른다. */
function rememberPinned(): void {
  const pinned = root.querySelector('[data-foms-home-step-pin]');
  if (pinned) rememberStep(attr(pinned, 'data-foms-home-step-pin'));
}

export function startSteps(): void {
  if (!root.querySelector('[data-foms-step-base]')) return;
  rememberPinned();
  root.addEventListener('click', onClick);
  const screen: StepScreen = { showUndo, clearUndo, say, releaseLock };
  shared.screen = screen;
  keepShared();
  stopWhenRemoved(root, [() => { if (shared.screen === screen) shared.screen = null; }]);
  lockAfterSave();
  showUndo();
}
