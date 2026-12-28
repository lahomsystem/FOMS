/** 표의 전화번호에 줄표를 넣는다. */

const DIGITS_IN_GROUPS: Record<number, number[]> = { 8: [4, 4], 9: [2, 3, 4], 10: [3, 3, 4], 11: [3, 4, 4], 12: [4, 4, 4] };

function groupsOf(digits: string): number[] | undefined {
  if (digits.length === 10 && digits.startsWith('02')) return [2, 4, 4];
  if (digits.length === 10 && digits.startsWith('0504')) return [4, 3, 3];
  return DIGITS_IN_GROUPS[digits.length];
}

/** 너무 짧거나 긴 번호는 적힌 그대로 둔다. */
function formatPhone(phone: string): string {
  const digits = phone.replace(/[^0-9]/g, '');
  const groups = groupsOf(digits);
  if (!groups) return phone;
  let from = 0;
  return groups.map((size) => digits.slice(from, from += size)).join('-');
}

export function startPhones(): void {
  document.querySelectorAll('td.th-phone').forEach((cell) => {
    const phone = cell.textContent.trim();
    if (phone) cell.textContent = formatPhone(phone);
  });
}
