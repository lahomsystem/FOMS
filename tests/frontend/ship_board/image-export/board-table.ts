/** 그림 저장 시험에 쓰는 출고 표. 화면이 그리는 이름과 속성만 담는다. */

export interface RowParts {
  attrs?: string;
  customer?: string;
  orderer?: string;
  product?: string;
  spec?: string;
  load?: string;
  address?: string;
  time?: string;
  drawing?: string;
  workers?: string;
  workerAttrs?: string;
  manager?: string;
}

export const productLines = (...names: string[]): string =>
  names.map((name) => `<div class="shipment-product-line">${name}</div>`).join('');

export const specLines = (...sizes: string[]): string =>
  sizes.map((size) => `<div class="shipment-spec-line">${size}</div>`).join('');

/** 품목마다 상차 공장. 빈 목록은 아직 안 고른 품목이다. */
export const loadChips = (...places: number[][]): string =>
  places.map((line) => `<div class="shipment-load-line">${line.map((p) => `<span data-load-chip data-load-place="${p}">${p}</span>`).join('')}</div>`).join('');

export function row(parts: RowParts = {}): string {
  return `<tr class="shipment-row" ${parts.attrs ?? ''}>
    <td data-label="고객">${parts.customer ?? '<div>시험고객 <span class="badge">자가실측</span><span class="ship-paid">잔금 완료</span></div><small> 010-0000-0000 </small>'}</td>
    <td data-label="대리점(발주사)">${parts.orderer ?? '<span>시험  대리점</span>'}</td>
    <td data-label="제품">${parts.product ?? productLines('붙박이장')}</td>
    <td data-col-key="spec">${parts.spec ?? specLines('2400')}</td>
    <td data-col-key="load">${parts.load ?? loadChips([1])}</td>
    <td data-col-key="address">${parts.address ?? '<span class="shipment-address-text" title="기본 주소">시험시 시험로 1</span>'}</td>
    <td data-label="시공시간">${parts.time ?? '<input value="오전 9시">'}</td>
    <td data-label="도면담당자">${parts.drawing ?? '<span>도면가</span><span>도면나</span>'}</td>
    <td data-col-key="construction_workers" ${parts.workerAttrs ?? ''}>${parts.workers ?? '<span>기사가</span>'}</td>
    <td data-label="담당자">${parts.manager ?? '담당가'}</td>
    <td><button type="button">상세</button></td>
  </tr>`;
}

export const items = (...names: (string | null)[]): string => `data-ship-img-items='${JSON.stringify(names)}'`;

export const group = (inner: string, attrs = ''): string => `<tr class="shipment-grp-row" ${attrs}><td colspan="11">${inner}</td></tr>`;

export const table = (...rows: string[]): string =>
  `<div class="shipment-table-wrapper"><table id="shipment-dashboard-table" class="shipment-table"><thead><tr><th>고객</th></tr></thead><tbody>${rows.join('')}</tbody></table></div>`;

export const summary = (homes: string): string =>
  `<div data-load-summary><b data-ls="homes">${homes}</b><b data-ls="items"> 5 </b><b data-ls="one">2</b><b data-ls="two">1</b><b data-ls="both">1</b></div>`;

export const board = (inner: string, date = '<input name="date" value="2026-12-16">'): string =>
  `<div class="erp-dashboard-shipment">${date}<button id="btn-export-image"><i class="fas fa-image"></i> 이미지 저장</button>${inner}</div>`;
