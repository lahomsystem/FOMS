/** 시공 기사님 휴대폰의 체크리스트. 스크립트는 한 번만 돌고, 화면이 바뀔 때마다 새 화면에 다시 그린다. */
import { toggle } from './check';
import { drawDetail, followDrawing, scrollToList } from './detail';
import { drawGate, followGate } from './gate';
import { drawLines } from './line';
import { clickViewer, closeViewer, drawViewer, openViewer } from './viewer';

const SWAPPED = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'];

function redraw(): void {
  drawLines();
  drawDetail();
  drawGate();
  drawViewer();
}

/** 이미 지켜보는 화면. 화면 하나가 바뀔 때 두 가지 소식이 함께 올 수 있다. */
let watched: Element | null = null;

function begin(): void {
  closeViewer();
  redraw();
  const root = document.querySelector('.erp-construction-dashboard');
  if (!root || root === watched) return;
  watched = root;
  followDrawing();
  followGate();
  scrollToList();
}

/** 번호는 크게 보기 링크 안에 있다. 링크보다 먼저 받아 도면 창이 함께 열리지 않게 한다. */
function onClick(event: MouseEvent): void {
  const target = event.target as Element;
  const row = target.closest<HTMLElement>('[data-cl-tick], [data-cl-go]');
  const { clOrder: orderId, clSheet: sheetId, clRow: rowId } = row?.dataset ?? {};
  if (!row || !orderId || !sheetId || !rowId) {
    clickViewer(target, (at) => void toggle(Number(at.orderId), at.sheetId, at.rowId, redraw));
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  if ('clTick' in row.dataset) void toggle(Number(orderId), sheetId, rowId, redraw);
  else openViewer({ orderId, sheetId, rowId }, row);
}

document.addEventListener('click', onClick, { capture: true }); // perf-ok: 템플릿의 data-foms-run-once 로 탭마다 한 번만 도는 파일이다
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') closeViewer(); }); // perf-ok: 템플릿의 data-foms-run-once 로 탭마다 한 번만 도는 파일이다
window.addEventListener('resize', drawViewer); // perf-ok: 템플릿의 data-foms-run-once 로 탭마다 한 번만 도는 파일이다
for (const name of SWAPPED) document.addEventListener(name, begin); // perf-ok: 템플릿의 data-foms-run-once 로 탭마다 한 번만 도는 파일이다
begin();
