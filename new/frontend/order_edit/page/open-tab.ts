/** 다른 화면이 주소에 적어 보낸 탭을 열고, 짚어 준 자리로 데려간다. 예: ?open=erp-order&focus=attachments&category=drawing */
import { ask } from '../../shell/hub';
import { afterFirstFill } from '../shared/first-fill';
import { focusAsDrawing, focusAssignee, focusAttachments, type Bootstrap } from './open-tab-focus';

function openTab(): void {
  const asked = new URLSearchParams(window.location.search);
  const target = asked.get('open');
  if (target !== 'erp-order' && target !== 'erp-estimate') return;
  const tabs = ask<Partial<Bootstrap>>('bootstrap')?.Tab;
  const button = document.getElementById(`${target}-tab`);
  if (!tabs || !button) return;
  if (target === 'erp-order') {
    const focus = (asked.get('focus') || '').trim();
    if (focus === 'assignee') focusAssignee(button);
    else if (focus === 'attachments') focusAttachments(button, (asked.get('category') || '').trim().toLowerCase());
    else if (focus === 'as-drawing') setTimeout(focusAsDrawing, 300);
  }
  tabs.getOrCreateInstance(button).show();
}

/** 다른 화면에 끼워 넣은 주문서에서는 움직이지 않는다. */
export function startOpenTab(): void {
  if (!document.getElementById('edit-order-page')) return;
  document.addEventListener('DOMContentLoaded', () => { // perf-ok: 문서마다 한 번만 울린다
    // 견적서는 주문서에 채운 값을 읽어 먼저 저장하고 그리므로, 값이 다 채워진 뒤에 연다.
    afterFirstFill(() => {
      try {
        openTab();
      } catch { /* 탭을 못 열어도 주문서는 그대로 쓸 수 있어야 한다 */ }
    });
  });
}
