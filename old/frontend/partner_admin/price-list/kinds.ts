/** 줄마다 정하는 계산 방법과 단위. */

/** [적어 두는 값, 화면 이름, 설명] */
export const KINDS: readonly (readonly [string, string, string])[] = [
  ['ja', '자 단가', '가로 ÷ 300으로 자 수를 구해 단가를 곱합니다. 자 수는 소수 한 자리까지 반올림합니다(12.35 → 12.4).'],
  ['meter', 'm 단가', '가로 ÷ 1,000으로 m 수를 구해 단가를 곱합니다(주방처럼 m로 파는 것). 옵션이면 고른 m 수 × 단가.'],
  ['band', '크기 구간', '가로(또는 깊이)가 어느 구간에 드는지 보고 같은 묶음에서 한 줄을 고릅니다. 가장 큰 구간보다 크면 "넘치면 이 줄"을 더합니다.'],
  ['over', '넘친 만큼', '가장 큰 구간을 넘은 길이를 정한 mm로 나눠 올림한 수 × 단가. 예: 250mm 넘침, 100mm마다 → 3'],
  ['count', '고른 수', '협력사가 고른 수 × 단가. 예: 서랍 · 거울 도어 · 피닉스바 손잡이 · 조명'],
  ['fixed', '정해진 값', '고르기만 하면 값이 정해지는 제품. 예: 서랍장 3단']
];

/** 계산 방법의 화면 이름. */
export const KIND_LABEL: Record<string, string> = Object.fromEntries(KINDS.map(function (k) { return [k[0], k[1]]; }));

/** 표시마다 붙는 색 이름. 'included' 는 금액이 없는 줄이다. */
const BADGE_COLOR: Record<string, string> = {
  ja: 'foms-pl-kb--ja', meter: 'foms-pl-kb--meter', band: 'foms-pl-kb--band', over: 'foms-pl-kb--over',
  count: 'foms-pl-kb--count', fixed: 'foms-pl-kb--fixed', included: 'foms-pl-kb--included'
};

/** 이름 옆에 붙는 작은 표시의 모양. */
export function badgeClass(kind: string): string { return 'foms-pl-kb ' + (BADGE_COLOR[kind] || ''); }

export const UNITS = ['자', 'm', '개', '짝', '통', '단', '식'];

export function kindHelp(kind: string): string {
  const row = KINDS.filter(function (k) { return k[0] === kind; })[0];
  return row ? row[2] : '';
}
