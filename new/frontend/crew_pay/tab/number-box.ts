/** 치는 동안 천 단위 쉼표를 넣어 주는 숫자 칸. */

/** 숫자와 첫 점만 남기고 쉼표를 넣는다. 숫자가 없으면 빈 글이다. */
export function withCommas(value: string | number | null | undefined): string {
  const [whole = '', ...rest] = String(value ?? '').replace(/[^\d.]/g, '').split('.');
  const grouped = whole.replace(/^0+(?=\d)/, '').replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return rest.length ? `${grouped}.${rest.join('')}` : grouped;
}

/** 정수 칸의 값. 숫자가 하나도 없으면 null 이다. 소수 칸은 `readDecimal` 로 읽는다. */
export function numberIn(box: HTMLInputElement): number | null {
  const digits = box.value.replace(/\D/g, '');
  return digits ? parseInt(digits, 10) : null;
}

/** 숫자를 `count` 개 지난 자리. 쉼표가 끼어도 치던 숫자 바로 뒤에 커서가 남는다. */
function placeAfter(text: string, count: number): number {
  let place = 0;
  for (let seen = 0; place < text.length && seen < count; place += 1) {
    if (/[\d.]/.test(text.charAt(place))) seen += 1;
  }
  return place;
}

function tidy(box: HTMLInputElement): void {
  const typed = box.value;
  const caret = box.selectionStart ?? typed.length;
  const tidied = withCommas(typed);
  if (tidied === typed) return;
  box.value = tidied;
  const place = placeAfter(tidied, typed.slice(0, caret).replace(/[^\d.]/g, '').length);
  box.setSelectionRange(place, place);
}

/** 글 칸 하나를 쉼표 칸으로 만든다. */
export function groupDigits(box: HTMLInputElement): void {
  box.value = withCommas(box.value);
  box.addEventListener('input', () => tidy(box));
}
