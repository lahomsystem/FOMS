/** 도면 담당자 지정 창의 '저장'과 도면 수정 요청 창의 '수정 요청 보내기'. */
import { ask } from '../../shell/hub';

/** 단추 → 그 일을 하는 옛 스크립트(erp-dashboard-drawing.js)의 함수 이름. */
const JOBS = {
  '[data-board-save-draftsmen]': 'saveDraftsmanAssignment',
  '[data-board-send-revision]': 'submitDrawingRevision',
};

export function bindWindows(root: HTMLElement): void {
  for (const [button, job] of Object.entries(JOBS)) {
    // 옛 스크립트는 이 파일보다 늦게 실리므로 누를 때 찾는다.
    root.querySelector(button)?.addEventListener('click', () => ask<() => unknown>(job)?.());
  }
}
