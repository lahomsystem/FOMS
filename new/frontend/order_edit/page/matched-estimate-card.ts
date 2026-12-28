/** 매칭된 견적서 한 장을 카드로 그린다. */
import { type Html, NOTHING } from '../../shell/html';
import { htmlAsWritten } from '../shared/html-as-written';
import { itemRows, noteLines, type EstimateItem } from './matched-estimate-items';
import { totalRows, type EstimateMoney } from './matched-estimate-totals';
import { formatNumber, type PaidAmount } from './matched-payment';

export interface Estimate {
  id: number;
  customer_name: string;
  created_at: string;
  estimate_data: EstimateMoney & { estimates?: EstimateItem[]; totalPrice?: number; notes?: string };
}

function cardHead({ id, customer_name: customer, created_at: created }: Estimate): Html {
  return htmlAsWritten`
                        <div class="card-header bg-light d-flex justify-content-between align-items-center">
                            <div>
                                <h6 class="m-0 font-weight-bold text-primary">
                                    <i class="fas fa-file-invoice-dollar me-2"></i>견적서 #${String(id)} - ${customer}
                                </h6>
                                <small class="text-muted">생성일: ${String(created)}</small>
                            </div>
                            <div class="d-flex flex-wrap gap-1 justify-content-end">
                                <button class="btn btn-sm btn-outline-danger unmatch-estimate-from-order-btn" 
                                        data-estimate-id="${String(id)}"
                                        title="매칭 해제">
                                    <i class="fas fa-unlink"></i> 매칭 해제
                                </button>
                                <button class="btn btn-sm btn-warning edit-estimate-from-order-btn" 
                                        data-estimate-id="${String(id)}"
                                        title="견적 수정">
                                    <i class="fas fa-edit"></i> 수정
                                </button>
                            </div>
                        </div>`;
}

function estimateNotes(notes: string | undefined): Html {
  if (!notes) return NOTHING;
  return htmlAsWritten`
                        <div class="card-footer bg-light border-top border-dark border-opacity-50">
                            <div class="d-flex align-items-start">
                                <i class="fas fa-sticky-note text-dark me-2 mt-1 order-match-note-icon"></i>
                                <div class="flex-grow-1">
                                    <strong class="text-dark d-block mb-2 order-match-foot-title">
                                        전체 견적 비고:
                                    </strong>
                                    <div>
                                        ${noteLines(notes)}
                                    </div>
                                </div>
                            </div>
                        </div>
                    `;
}

function shippingNote({ shipping_cost: cost = 0, shipping_included: included }: EstimateMoney): Html {
  if (!(cost > 0)) return NOTHING;
  const [color, text] = included ? ['text-success', '최종 금액에 포함됨'] : ['text-info', '별도 표기 (최종 금액 미포함)'];
  return htmlAsWritten`
                        <div class="card-footer bg-light border-top border-dark border-opacity-50 order-match-shipping">
                            <div class="d-flex align-items-start">
                                <i class="fas fa-truck text-primary me-2 mt-1 order-match-shipping-icon"></i>
                                <div class="flex-grow-1">
                                    <strong class="text-primary d-block mb-2 order-match-foot-title">
                                        배송비:
                                    </strong>
                                    <div class="d-flex align-items-center flex-wrap">
                                        <span class="badge bg-primary text-white px-3 py-2 order-match-shipping-cost">
                                            ${formatNumber(cost)}원
                                        </span>
                                        <small class="text-muted ms-2">(지방시공/자가실측/특정 지역)</small>
                                        <small class="${color} ms-2 fw-bold">
                                            <i class="fas fa-info-circle"></i> ${text}
                                        </small>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `;
}

export function estimateCard(estimate: Estimate, paid: PaidAmount): Html {
  const data = estimate.estimate_data;
  return htmlAsWritten`
                    <div class="card mb-3 border-left-info shadow-sm">${cardHead(estimate)}
                        <div class="card-body p-0">
                            <div class="table-responsive">
                                <table class="table table-bordered table-striped mb-0 order-match-table">
                                    <thead class="table-primary text-dark">
                                        <tr>
                                            <th>제품명</th>
                                            <th>규격(mm)</th>
                                            <th>상세 옵션</th>
                                            <th class="text-end">금액</th>
                                        </tr>
                                    </thead>
                                    <tbody>${itemRows(data.estimates || [])}</tbody>
                                    <tfoot>${totalRows(data, paid)}</tfoot>
                                </table>
                            </div>${estimateNotes(data.notes)}${shippingNote(data)}
                        </div>
                    </div>
                `;
}
