/** 휴대폰 창에서 펼쳐 둔 줄. 한 번에 하나만 펼치고, 처리한 줄은 접는다. */

let openKey = '';

/** 펼친 줄의 이름표. 펼친 줄이 없으면 빈 글자. */
export function openRow(): string {
  return openKey;
}

export function toggleRow(key: string): void {
  openKey = openKey === key ? '' : key;
}

export function closeRow(): void {
  openKey = '';
}
