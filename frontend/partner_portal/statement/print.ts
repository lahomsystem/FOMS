/** 인쇄 화면의 "인쇄 · PDF 저장" 단추. */
document.addEventListener('click', (ev) => {
  if ((ev.target as Element).closest?.('[data-psf-print]')) window.print();
});

export {};
