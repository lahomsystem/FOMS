/** 내 시공비 화면의 시작 파일. 문의 창과 도면 크게 보기를 잇고, 알림에서 들어오면 문의한 줄로 내려간다. */

import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { openDrawing } from './my/drawings';
import { InquirySheet } from './my/sheet';

function wireSheet(root: HTMLElement): void {
  const panel = root.querySelector<HTMLElement>('[data-ip-sheet]');
  if (!panel) return;
  const sheet = new InquirySheet(root, panel);
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>('[data-ip-ask]');
    if (!button || !root.contains(button)) return;
    event.preventDefault();
    sheet.open(button);
  });
  const onKey = (event: KeyboardEvent): void => sheet.closeOnEscape(event);
  document.addEventListener('keydown', onKey);
  stopWhenRemoved(root, [() => document.removeEventListener('keydown', onKey)]);
}

/** 알림에서 들어온 문의(?ask=)는 서버가 그 날을 펼쳐 두니 그 줄로 내려간다. */
function focusAsked(root: HTMLElement): void {
  const id = root.getAttribute('data-focus-id');
  if (!id) return;
  const num = id.replace(/[^0-9]/g, ''); // 한 줄에 문의가 여럿이면 data-inq-ids 에 번호가 모두 실려 있다
  const line = root.querySelector<HTMLElement>(`[data-inq-id="${num}"], [data-inq-ids~="${num}"]`);
  if (!line) return;
  const day = line.closest('details');
  if (day) day.open = true;
  line.classList.add('is-focus');
  line.scrollIntoView({ block: 'center' });
}

// 옛 스크립트는 window 에 이름을 남기지 않아 둘째 칸이 비었다. 문서에 남는 것은 사라진 옛 문의 창을 닫는 Esc 하나라 새 화면과 겹치지 않는다.
startScreen('[data-ip-root]', '', (root) => {
  wireSheet(root);
  root.addEventListener('click', openDrawing);
  focusAsked(root);
});
