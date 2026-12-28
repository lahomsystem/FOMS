/**
 * AI 제안 칸 채우기. 기능을 켰을 때만 싣는다.
 *
 * 템플릿은 숨긴 빈 자리만 그린다. 미리 그려 두는 조각에 사람마다 다른 값을 넣지 않으려는 것이다.
 * - `[data-graft-badge="pc|tablet"]` 위 아이콘 줄과 태블릿 옆 줄의 회사 지식(`[data-graft-count]` 는 승인 대기 수)
 * - `[data-graft-tile]` 폰의 승인 대기 칸
 * - `[data-graft-slot="주문 번호"][data-graft-cell]` 주문 줄의 AI 제안 칩
 * 볼 수 없는 사람이거나 로그인하지 않았으면 아무것도 보이지 않는다.
 */

import { offer } from '../../shell/hub';
import { onBoxClick } from './graft-cells-box';
import { scan, scanSoon, SLOT_SEL } from './graft-cells-paint';
import { once } from './once';

function bringsSlot(node: Node): boolean {
  if (node.nodeType !== 1) return false;
  const element = node as Element;
  return element.matches(SLOT_SEL) || !!element.querySelector(SLOT_SEL);
}

/** 새 자리를 가져온 조각만 본다. 칸에 글을 쓰는 것으로는 다시 돌지 않는다. */
function watchNewSlots(): void {
  if (!window.MutationObserver) return;
  new window.MutationObserver((records) => {
    if (records.some((record) => Array.prototype.some.call(record.addedNodes || [], bringsSlot))) scanSoon();
  }).observe(document.documentElement, { childList: true, subtree: true });
}

once('__FOMS_GRAFT_CELLS_BOUND', () => {
  document.addEventListener('click', onBoxClick);
  document.addEventListener('foms:erp-shell-fragment-swapped', scanSoon);
  document.addEventListener('foms:main-content-swapped', scanSoon);
  watchNewSlots();
  offer('FOMS_GRAFT_CELLS', { scan }, { forOldScripts: true });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { scan(); }, { once: true });
  else scan();
});
