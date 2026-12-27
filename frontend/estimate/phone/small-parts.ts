/** 휴대폰 화면의 여러 자리가 함께 쓰는 작은 것. */

/** 칸 이름 옆에 붙는 작은 글. 없으면 만든다. */
export function labelBadge(containerId: string): HTMLElement | null {
  const label = document.getElementById(containerId)?.closest('.mb-3')?.querySelector('.form-label');
  if (!label) return null;
  const found = label.querySelector<HTMLElement>('.wd-sec-badge');
  if (found) return found;
  const badge = document.createElement('span');
  badge.className = 'wd-sec-badge';
  label.append(badge);
  return badge;
}

/** 숫자 칸을 누르면 숫자 자판이 뜬다. */
export function useNumberKeys(scope: ParentNode): void {
  for (const input of scope.querySelectorAll('input[type="number"]:not([inputmode])')) input.setAttribute('inputmode', 'numeric');
}
