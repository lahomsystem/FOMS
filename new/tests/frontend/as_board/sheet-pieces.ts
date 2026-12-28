/** 휴대폰 AS 다시 접수 단추와 서랍. 템플릿이 그리는 것 가운데 스크립트가 찾는 자리만 담는다. */

export function opener(id = 7, more = ''): string {
  return `<button type="button" class="as-reintake-btn" data-as-reintake-open data-order-id="${id}" data-as-customer-name=" 홍길동 "
    data-as-main-names="김철수" data-as-assignee-names="" data-as-history-line="1차 김철수" data-as-next-cycle-no="3"
    data-prev-ordinal="2" data-prev-unknown="0" data-prev-received="2026-11-01" data-prev-completed="2026-11-20" data-prev-billing="무상"
    ${more}><i class="fas fa-rotate-left"></i><span>재접수</span></button>`;
}

/** 머리 줄에 쓸 값이 하나도 없는 단추. */
export const BARE = '<button type="button" data-as-reintake-open data-order-id="9">재접수</button>';

/** 이력 시작 전 건의 단추. */
export const UNKNOWN = `<button type="button" data-as-reintake-open data-order-id="8" data-as-next-cycle-no="0" data-prev-ordinal="1"
  data-prev-unknown="1" data-as-assignee-names="이영희">재접수</button>`;

export const SHEET = `<div class="offcanvas" id="erp-as-reintake-sheet"><h2 data-as-reintake-title>AS 접수</h2><p data-as-reintake-sub></p>
  <details data-as-reintake-prev hidden><summary>지난 AS 보기</summary><div data-as-reintake-prev-body></div></details>
  <textarea data-as-reintake-content></textarea><input type="checkbox" data-as-reintake-recurrence>
  <input type="text" data-as-reintake-worker list="datalist-construction-workers"><input type="checkbox" data-as-reintake-fault>
  <div><button type="button" class="seg is-on" data-as-reintake-billing="free">무상</button>
    <button type="button" class="seg" data-as-reintake-billing="paid"><b>유상</b></button></div>
  <div data-as-reintake-amount-wrap hidden><input type="number" data-as-reintake-amount></div>
  <button type="button" data-as-reintake-photo><span data-as-reintake-photo-count>0개</span></button>
  <input type="file" data-as-reintake-files multiple hidden><p data-as-reintake-status hidden></p>
  <button type="button" data-as-reintake-submit>AS 접수하기</button></div>`;
