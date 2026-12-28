/** 탭이 보이면 자료를 받고, 표와 숫자 칸을 누르면 내역 창과 확인 필요를 연다. */

import { slot } from './dom';
import { reload } from './load';
import type { Tab } from './state';

const TAB_NAME = 'installer-pay';
const ACTIVE = 'data-settlement-active-tab';
const ISSUES_OF = 'data-settlement-ip-issues-for';
const OPEN = 'data-settlement-ip-open';
const ROW = 'data-settlement-ip-row';
/** 줄 안에서 따로 눌리는 것. */
const OWN_CLICK = 'button, a, input, label, select';

/** 표에서 누른 자리가 열 내역 창. 열 것이 없으면 null 이다. */
function workerAt(target: Element): string | null {
  // 맨 앞 '확인 끝' 칸은 잘못 눌러도 내역 창이 열리지 않게 한다.
  if (target.closest('td.s-ip-ckcell')) return null;
  const opener = target.closest(`[${OPEN}]`);
  if (opener) return opener.getAttribute(OPEN);
  const row = target.closest(`tr[${ROW}]`);
  return row && !target.closest(OWN_CLICK) ? row.getAttribute(ROW) : null;
}

function handleClick({ boxes, parts, state }: Tab, target: Element): void {
  const issues = target.closest(`[${ISSUES_OF}]`);
  if (issues) {
    parts.issues.show({ worker: issues.getAttribute(ISSUES_OF) ?? '' });
    return;
  }
  if (state.mode === 'year') return;
  if (target.closest(slot('checks'))) {
    parts.issues.show();
    return;
  }
  if (!boxes.rows.contains(target)) return;
  const worker = workerAt(target);
  if (worker !== null) parts.detail.open(worker);
}

/** 표와 숫자 칸을 누르는 일을 잇는다. 줄은 다시 그려지므로 탭 전체에서 듣는다. */
export function listenToTable(tab: Tab): void {
  tab.root.addEventListener('click', (event) => handleClick(tab, event.target as Element));
}

function loadOnce(tab: Tab): void {
  if (tab.state.loaded) return;
  tab.state.loaded = true;
  void reload(tab);
}

/** 정산 화면의 다른 탭에 있는 동안에는 자료를 받지 않는다. 다른 탭으로 옮기면 내역 창을 닫는다. */
export function loadWhenActive(tab: Tab): void {
  const shell = tab.root.closest(`[${ACTIVE}]`);
  if (!shell) {
    loadOnce(tab);
    return;
  }
  const isActive = (): boolean => shell.getAttribute(ACTIVE) === TAB_NAME;
  if (isActive()) loadOnce(tab);
  const observer = new MutationObserver(() => {
    if (isActive()) loadOnce(tab);
    else if (tab.state.panelKey) tab.parts.detail.close();
  });
  observer.observe(shell, { attributes: true, attributeFilter: [ACTIVE] });
  tab.stops.push(() => observer.disconnect());
}
