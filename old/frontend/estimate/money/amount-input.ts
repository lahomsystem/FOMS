/** 금액 칸에 적는 대로 천 단위 쉼표를 넣는다. */

import { hear } from '../base/leaving';
import { formatPrice } from '../base/numbers';

/** 가로 칸은 넣지 않는다. 가로에서는 쉼표가 항을 나누는 글자다. */
const AMOUNT_FIELDS = [
  '.base-manual-price30', '.base-manual-price1m', '.base-additional-fee-amount', '#globalCouponValue', '#shippingCost',
  '[data-option-price]', '.wdc2-dinput', '.wdc2-oamt', '.wdc2-subfee__amt', '.wdc2-directcell__amt',
  '.wdc2-psheet__in[inputmode="numeric"]',
].join(',');

/** 커서는 끝에서 센 자리에 둔다. 앞에 쉼표가 늘거나 줄어도 적던 숫자 뒤에 그대로 있다. */
export function formatAmountInput(input: HTMLInputElement): void {
  const written = input.value;
  const formatted = formatPrice(written);
  if (formatted === written) return;
  const caret = input.selectionStart;
  input.value = formatted;
  // 커서 자리를 알려 주지 않는 칸은 커서를 옮길 수도 없다.
  if (caret === null) return;
  const place = Math.max(0, formatted.length - (written.length - caret));
  input.setSelectionRange(place, place);
}

function formatWhileTyping(event: Event): void {
  // 한글을 조합하는 중에 값을 바꾸면 적던 글자가 깨진다.
  if ((event as InputEvent).isComposing) return;
  const { target } = event;
  if (target instanceof HTMLInputElement && target.matches(AMOUNT_FIELDS)) formatAmountInput(target);
}

/** 구성품과 옵션 줄은 나중에 생기므로 문서에서 한 번에 듣는다. */
export function startAmountInputs(): void {
  hear(document, 'input', formatWhileTyping);
}
