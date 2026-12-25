/** 영업 수수료 탭에서 쓰는 낱말과 안내 글. */

export const DEAL_LABELS: Readonly<Record<string, string>> = {
  LAHOM: '라홈', HAUD: '하우드', PERSONAL: '개인영업', MANUAL: '회계팀 지정', // noqa: FOMS1 — 거래구분 이름은 화면에 늘 쓰던 말
};
export const STATE_LABELS: Readonly<Record<string, string>> = {
  WAIT_COST: '시공비 기다림', WAIT_RATE: '요율 정해 주세요', FORECAST: '예상',
};
/** 조사까지 붙인 이름. "발주사를 11-12에 바꿨어요" 처럼 잇는다. */
export const SELF_EDIT_LABELS: Readonly<Record<string, string>> = {
  'parties.orderer.name': '발주사를',
  'schedule.measurement.date': '실측일을',
  'schedule.construction.date': '시공일을',
  'totals.shipping_price': '출고가를',
  'parties.manager.name': '대표 담당을',
  'parties.manager.names': '담당 명단을',
};
export const STALE_MESSAGE = '그사이 다른 사람이 고쳤어요. 새 값으로 바꿔 놓았어요.';
export const NETWORK_MESSAGE = '연결이 끊겼어요. 잠시 뒤 다시 해 주세요.';
export const NO_FREELANCER = '켜진 프리랜서가 없어요. 오른쪽 위 "요율 · 시작 달 설정"에서 먼저 추가해 주세요.';
export const EMPTY_TEXT = {
  completion: '이 달까지 시공 완료된 주문이 없어요.',
  measurement: '이 달에 실측한 주문이 없어요.',
};
