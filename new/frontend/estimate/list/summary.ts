/** 견적 목록 끝에 붙는 전체 합계 칸의 틀. 금액은 `calculateTotalEstimates` 가 채운다. */
import { html, NOTHING, type Html } from '../../shell/html';

const FINAL = html`
  <div class="card-body">
    <h6 class="card-title mb-3">최종 견적</h6>
    <div class="final-price-display mb-2" id="totalAllFinalPrice">0원</div>
    <small class="text-muted" id="totalAllCouponInfo">쿠폰가 미적용</small>
  </div>`;

function amountRow(label: string, id: string, margin: string): Html {
  return html`
    <div class="d-flex justify-content-between align-items-center ${margin}">
      <span>${label}</span>
      <strong id="${id}">0원</strong>
    </div>`;
}

/** 견적이 하나면 카드 옆 좁은 칸에 위아래로 쌓는다. */
function narrowBody(): Html {
  return html`
    ${amountRow('기본 견적 총합:', 'totalAllBasePrice', 'mb-2')}
    ${amountRow('추가 옵션 총합:', 'totalAllAdditionalPrice', 'mb-3')}
    <hr>
    <div class="card bg-light final-summary-card text-center mt-3">${FINAL}</div>`;
}

function wideBody(): Html {
  return html`
    <div class="row">
      <div class="col-md-6 mb-3">
        ${amountRow('기본 견적 총합:', 'totalAllBasePrice', 'mb-2')}
        ${amountRow('추가 옵션 총합:', 'totalAllAdditionalPrice', 'mb-2')}
        <hr>
        <div class="d-flex justify-content-between align-items-center">
          <span class="h5 mb-0">소계 합계:</span>
          <strong class="h4 text-primary mb-0" id="totalAllPrice">0원</strong>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card bg-light final-summary-card text-center">${FINAL}</div>
      </div>
    </div>`;
}

/** 위에 놓인 카드들과 너비를 맞춘다. */
function columnOf(count: number): string {
  if (count === 1) return 'col-md-6 col-lg-3';
  if (count === 2) return 'col-md-12 col-lg-6';
  return count === 3 ? 'col-md-12 col-lg-9' : 'col-md-12 col-lg-12';
}

export function summaryHtml(count: number): Html {
  return html`
    ${count === 2 ? html`<div class="w-100 d-none d-lg-block"></div>` : NOTHING}
    <div class="${columnOf(count)} mt-3" id="totalEstimatesSummary">
      <div class="card border-primary">
        <div class="card-header bg-primary text-white">
          <h5 class="mb-0"><i class="fas fa-calculator"></i> 전체 견적 총 합계</h5>
        </div>
        <div class="card-body">${count === 1 ? narrowBody() : wideBody()}</div>
      </div>
    </div>`;
}
