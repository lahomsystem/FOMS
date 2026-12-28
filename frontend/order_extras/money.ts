/** 금액 칸. 치는 대로 쉼표와 '원'을 붙인다. */

export function coerce(text: string): number {
  const digits = text.replace(/[^0-9]/g, '');
  return digits ? parseInt(digits, 10) : 0;
}

export const won = (amount: number): string => `${amount.toLocaleString('ko-KR')}원`;

/** 뒤에서부터 센 자리를 지켜, 가운데 숫자를 고쳐도 커서가 끝으로 튀지 않게 한다. '원' 뒤로는 가지 않는다. */
function format(input: HTMLInputElement): void {
  const fromEnd = Math.max(1, input.value.length - (input.selectionStart ?? input.value.length));
  const amount = coerce(input.value);
  input.value = amount > 0 ? won(amount) : '';
  if (document.activeElement !== input) return;
  const caret = Math.max(0, input.value.length - fromEnd);
  input.setSelectionRange(caret, caret);
}

/** 커서가 '원' 뒤에 있을 때 지우면 '원'만 지워져 도로 붙는다. 그 앞 숫자가 지워지게 커서를 옮겨 둔다. */
function stepBeforeWon(event: KeyboardEvent): void {
  const input = event.currentTarget as HTMLInputElement;
  const end = input.value.length;
  if (event.key !== 'Backspace' || !input.value.endsWith('원') || input.selectionStart !== end) return;
  input.setSelectionRange(end - 1, end - 1);
}

export function moneyInput(className: string, amount: number): HTMLInputElement {
  const input = document.createElement('input');
  input.type = 'text';
  input.inputMode = 'numeric';
  input.maxLength = 24;
  input.placeholder = '0원';
  input.className = className;
  input.value = amount > 0 ? won(amount) : '';
  input.setAttribute('aria-label', '금액');
  input.addEventListener('keydown', stepBeforeWon);
  input.addEventListener('input', () => format(input));
  return input;
}
