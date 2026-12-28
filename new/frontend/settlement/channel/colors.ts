/** 네이버 정산 탭의 그래프 색. 쌓은 막대는 한 금액을 나눈 것이라 한 파랑의 진하기로만 가른다. */

export const UP_COLOR = '#2a78d6';
/** 줄었다는 뜻일 뿐 나쁘다는 뜻이 아니라서 빨강을 쓰지 않는다. */
export const DOWN_COLOR = '#eb6834';
export const TOTAL_COLOR = '#104281';
export const PREVIOUS_COLOR = '#8a94a3';
export const HOLDBACK_COLOR = '#b45309';
export const MATCH_COLOR = '#1baf7a';

/** 정산 금액을 이루는 셋. */
export const LAYERS = [
  { key: 'normal', label: '일반 정산', color: '#104281' },
  { key: 'quick', label: '빠른 정산', color: '#2a78d6' },
  { key: 'deduction_restore', label: '공제 환급', color: '#86b6ef' },
] as const;

/** 수수료 종류마다의 색. 큰 금액부터 차례로 준다. */
const KIND_COLORS = ['#2a78d6', '#eb6834', '#1baf7a', '#7b4bd6', '#b45309', '#0f8a8a'];

export function kindColor(index: number): string {
  return KIND_COLORS[index] ?? '#8a94a3';
}
