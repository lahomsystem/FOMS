/** 찾은 말이 든 주문 줄을 표시하고 첫 줄로 옮겨 간다. */

// 검색 결과 하이라이트 및 스크롤
const searchQuery = window.ERPUtils.safeJsonParse(document.querySelector('.regional-dashboard').dataset.board, {}).searchQuery;
