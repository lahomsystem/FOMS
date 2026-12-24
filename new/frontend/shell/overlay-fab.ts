/**
 * 창(offcanvas)이나 팝업(modal)이 열린 동안 html 에 foms-overlay-open 을 달아 + 단추를 숨긴다.
 * + 단추가 창보다 위에 있어 필터 창의 날짜 칸을 가리기 때문이다. 숨기는 일은 foms-shell.css 가 한다.
 */
const OPEN_OVERLAYS = '.offcanvas.show, .offcanvas.showing, .modal.show';

function markOverlay(open: boolean): void {
  document.documentElement.classList.toggle('foms-overlay-open', open);
}

/** 창이 겹쳐 열렸을 수 있으므로, 하나가 닫혀도 남은 창이 있으면 표시를 그대로 둔다. */
function markRemaining(): void {
  markOverlay(document.querySelector(OPEN_OVERLAYS) !== null);
}

for (const opening of ['show.bs.offcanvas', 'show.bs.modal']) {
  document.addEventListener(opening, () => markOverlay(true));
}
// 셸이 화면 조각을 갈아 끼우면 열린 창이 닫힘 신호 없이 사라지기도 한다.
for (const closing of ['hidden.bs.offcanvas', 'hidden.bs.modal', 'foms:erp-shell-fragment-swapped']) {
  document.addEventListener(closing, markRemaining);
}
