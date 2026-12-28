/** QR 라벨 화면의 '인쇄' 단추를 누르면 브라우저 인쇄 창을 연다. 단추가 없으면 아무것도 하지 않는다. */
export function startLabelPrint(): void {
  const button = document.querySelector('[data-foms-label-print]');
  button?.addEventListener('click', () => {
    window.print();
  });
}
