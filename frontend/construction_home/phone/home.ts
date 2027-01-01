/** 휴대폰의 첫 화면과 현장 상세에서 누르는 것을 묶는다. */
import { openDrawingViewer, selectDrawing, settleRounds } from './drawings';
import { bindEvidence } from './evidence';
import { onTabClick, onTabKeydown } from './tabs';
import { bindWeek } from './week';

/** 새 창으로 열려고 누른 것과 다른 스크립트가 이미 맡은 누름은 그대로 둔다. */
function isPlainClick(event: MouseEvent): boolean {
  return !(event.defaultPrevented || event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
}

function onClick(event: MouseEvent): void {
  if (!isPlainClick(event)) return;
  const target = event.target as Element;
  const tab = target.closest<HTMLElement>('[data-fld-tab-key]');
  if (tab) {
    onTabClick(event, tab);
    return;
  }
  const thumb = target.closest<HTMLElement>('[data-fld-thumb]');
  if (thumb) {
    event.preventDefault();
    selectDrawing(thumb);
    return;
  }
  const rounds = target.closest('[data-spl-more]')?.closest('[data-fld-detail]');
  if (rounds) {
    // 상자를 펴고 접는 일은 분할시공 스크립트가 문서에서 맡으므로 그 뒤에 센다.
    setTimeout(() => settleRounds(rounds), 0);
    return;
  }
  const stage = target.closest<HTMLElement>('[data-fld-drawing-stage]');
  if (stage) openDrawingViewer(event, stage);
}

export function bindPhoneHome(root: HTMLElement): void {
  root.addEventListener('click', onClick);
  root.addEventListener('keydown', (event) => {
    const tab = (event.target as Element).closest<HTMLElement>('[data-fld-tab-key]');
    if (tab) onTabKeydown(event, tab);
  });
  bindEvidence(root);
  bindWeek(root);
}
