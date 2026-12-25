/**
 * 정산 화면 영업 수수료 탭의 시작 파일.
 *
 * 표 바깥의 조각은 여기서 `tab.parts` 에 끼우고 그 조각의 듣는 곳도 여기서 단다.
 * 탭 틀은 열린 탭을 알리는 이벤트를 쏘지 않으므로 틀 뿌리의 속성을 지켜보다가, 이 탭이 처음 열릴 때 자료를 받는다.
 */

import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { bindClose, syncCloseButton } from './tab/close';
import { loadClosings } from './tab/closings';
import { bindControls } from './tab/controls';
import { bindDeduct } from './tab/deduct';
import { ensureLoaded, syncControls } from './tab/load';
import { renderMix } from './tab/mix';
import { bindPeek, peekButton, peekClose, peekSync } from './tab/peek';
import { bindRowSave } from './tab/row-save';
import { makeTab, type Tab } from './tab/state';

const ACTIVE_TAB = 'data-settlement-active-tab';

function watchTab(tab: Tab): void {
  const shell = tab.root.closest(`[${ACTIVE_TAB}]`);
  if (!shell) {
    ensureLoaded(tab);
    return;
  }
  const opened = (): void => {
    if (shell.getAttribute(ACTIVE_TAB) === 'commission') ensureLoaded(tab);
  };
  opened();
  const observer = new MutationObserver(opened);
  observer.observe(shell, { attributes: true, attributeFilter: [ACTIVE_TAB] });
  stopWhenRemoved(tab.root, [() => observer.disconnect()]);
}

/** 표와 조회가 부르는 이음에 표 바깥의 조각을 끼운다. */
function fitParts(tab: Tab): void {
  tab.parts = {
    mix: { render: () => renderMix(tab) },
    closeBar: { sync: () => syncCloseButton(tab) },
    closings: { load: () => void loadClosings(tab) },
    peek: { button: peekButton, close: () => peekClose(tab), sync: () => peekSync(tab) },
  };
}

function start(root: HTMLElement): void {
  const tab = makeTab(root);
  if (!tab) return;
  fitParts(tab);
  bindControls(tab);
  bindRowSave(tab);
  bindDeduct(tab);
  bindClose(tab);
  bindPeek(tab);
  syncControls(tab);
  watchTab(tab);
}

startScreen('[data-foms-settlement-commission]', 'js/settlement/commission.js', start);
