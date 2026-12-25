/** 거르는 줄과 표의 줄, 칩 줄. */

/** 거르는 줄은 고르면 바로 거르고, 표의 줄은 어디를 눌러도 그 화면으로 간다. 줄 안의 링크와 단추는 제 일을 한다. */
export function bindBoard(): void {
  document.querySelectorAll<HTMLFormElement>('form[data-pp-autosubmit]').forEach((form) => {
    form.addEventListener('change', (ev) => {
      if ((ev.target as Element).matches('select, input[type="checkbox"], input[type="date"]')) form.submit();
    });
  });
  document.addEventListener('click', (ev) => {
    const target = ev.target as Element;
    const row = target.closest('[data-pp-row-href]');
    if (row && !target.closest('a, button')) window.location.href = row.getAttribute('data-pp-row-href')!;
  });
}

/** 고른 칩이 화면 밖에 있으면 무엇을 골랐는지 알 수 없으므로 보이게 가로로만 민다. */
export function revealActiveChip(): void {
  document.querySelectorAll('.foms-chip-strip').forEach((strip) => {
    const chip = strip.querySelector<HTMLElement>('.foms-chip.is-active');
    if (!chip) return;
    const left = chip.getBoundingClientRect().left - strip.getBoundingClientRect().left + strip.scrollLeft;
    if (left + chip.offsetWidth > strip.scrollLeft + strip.clientWidth || left < strip.scrollLeft) {
      strip.scrollLeft = Math.max(0, left - (strip.clientWidth - chip.offsetWidth) / 2);
    }
  });
}
