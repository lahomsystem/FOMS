/** 금액 읽기 · 쓰기와 10원 단위 올림. */

type Written = number | string | null | undefined;

/** 숫자로 읽지 못하면 0. */
export function numberOrZero(value: unknown): number {
  return Number(value) || 0;
}

/** 무한도 0 으로 본다. */
export function finiteOrZero(value: unknown): number {
  const number = Number(value);
  return Number.isFinite(number) ? number : 0;
}

export function ceilToTens(value: unknown): number {
  return Math.ceil(numberOrZero(value) / 10) * 10;
}

/** 직접 적은 30cm 단가에서 1cm 단가를 낸다. */
export function computeAutoPrice1cmFrom30cm(price30: unknown): number {
  return ceilToTens(numberOrZero(price30) / 30);
}

function digitsOf(value: Written): string {
  return value ? value.toString().replace(/[^\d]/g, '') : '';
}

/** 금액 칸에 적은 글에 쉼표를 넣는다. 숫자가 없으면 빈 글. */
export function formatPrice(value: Written): string {
  const digits = digitsOf(value);
  return digits ? parseInt(digits, 10).toLocaleString('ko-KR') : '';
}

/**
 * 금액 칸의 글을 숫자로 읽는다. 숫자만 남기므로 부호와 소수점은 사라진다.
 * 가로 칸에는 쓰지 않는다. 가로에서는 쉼표가 항을 나누는 글자다.
 */
export function parsePrice(value: Written): number {
  return parseFloat(digitsOf(value)) || 0;
}

export function formatNumber(value: number): string {
  return Math.round(value).toLocaleString('ko-KR');
}
