/** 이름판을 누른 칸 옆에 둔다. */
import { pageZoom } from '../../shell/zoom';

/** 화면 가장자리와 띄울 틈. */
const EDGE = 8;
/** 누른 칸과 띄울 틈. */
const GAP = 12;
/** 판을 누른 칸보다 이만큼 위에서 시작한다. */
const RISE = 24;

/** 칸 왼쪽에 둔다. 자리가 모자라면 오른쪽에 두고, 화면 밖으로 나가면 안으로 당긴다. */
export function place(panel: HTMLElement, cell: Element): void {
  if (panel.classList.contains('is-sheet')) return; // 휴대폰에서는 CSS 가 화면 아래에 붙인다
  const zoom = pageZoom();
  const { left: cellLeft, right: cellRight, top: cellTop } = cell.getBoundingClientRect();
  const width = panel.offsetWidth * zoom;
  const height = panel.offsetHeight * zoom;
  const onLeft = cellLeft - width - GAP;
  const left = onLeft < EDGE ? Math.min(cellRight + GAP, window.innerWidth - width - EDGE) : onLeft;
  const top = Math.min(cellTop - RISE, window.innerHeight - height - EDGE);
  panel.style.left = `${(window.scrollX + Math.max(EDGE, left)) / zoom}px`;
  panel.style.top = `${(window.scrollY + Math.max(EDGE, top)) / zoom}px`;
}
