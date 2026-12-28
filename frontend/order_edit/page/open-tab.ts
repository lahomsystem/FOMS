/** 다른 화면이 주소에 적어 보낸 탭을 열고, 짚어 준 자리로 데려간다. 예: ?open=erp-order&focus=attachments&category=drawing */
import { ask } from '../../shell/hub';
import { afterFirstFill } from '../shared/first-fill';
import { focusAsDrawing, focusAssignee, focusAttachments, type Bootstrap } from './open-tab-focus';

const ESTIMATE = 'erp-estimate';

function openTab(asked: URLSearchParams): void {
  const target = asked.get('open');
  if (target !== 'erp-order' && target !== ESTIMATE) return;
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
    const asked = new URLSearchParams(window.location.search);
    const open = (): void => {
      try {
        openTab(asked);
      } catch { /* 탭을 못 열어도 주문서는 그대로 쓸 수 있어야 한다 */ }
    };
    // 견적서는 서버에 있는 것을 받아 보이므로 바로 연다. 주문서는 데려갈 칸에 값이 채워진 뒤에 연다.
    if (asked.get('open') === ESTIMATE) open();
    else afterFirstFill(open);
  });
}
