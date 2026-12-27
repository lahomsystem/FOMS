/** 금액 칸의 쉼표. */

export function stripComma(text: string): string {
  return text.replace(/,/g, '');
}

/** 숫자만 남겨 쉼표를 넣는다. 숫자가 없으면 빈 글. */
export function addComma(value: string | number | null | undefined): string {
  const digits = String(value ?? '').replace(/[^\d]/g, '');
  return digits ? parseInt(digits, 10).toLocaleString('ko-KR') : '';
}

/** 쉼표가 있어도 읽고, 읽지 못하면 0. */
export function readWhole(text: string): number {
  return parseInt(stripComma(text), 10) || 0;
}

/** 적는 동안 쉼표를 넣는다. 커서는 뒤에서 센 자리에 그대로 둔다. */
export function formatWhileTyping(input: HTMLInputElement): void {
  input.addEventListener('input', (event) => {
    if ((event as InputEvent).isComposing) return;
    const raw = input.value;
    const formatted = addComma(raw);
    if (formatted === raw) return;
    const fromEnd = raw.length - (input.selectionStart ?? raw.length);
    input.value = formatted;
    const caret = Math.max(0, formatted.length - fromEnd);
    input.setSelectionRange(caret, caret);
  });
}
