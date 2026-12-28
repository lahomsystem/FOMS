/** 진행 중인 견적 목록의 카드 한 장. */
import { html, NOTHING, type Html } from '../../shell/html';
import { formatNumber } from '../base/numbers';
import type { EstimateItem } from '../base/types';
import { formatNotesText } from '../form/notes';
import { amountOf } from '../money/show-total';
import { deriveEstimateUnitPriceSummary } from '../money/unit-price';
import { isUnitPriceMetaVisible } from '../money/unit-price-view';
import { getProducts } from '../state';

export function displayNameOf({ displayName, productName, widthMm }: EstimateItem): string {
  return displayName || `${productName || ''} ${formatNumber(Number(widthMm))}mm`;
}

function wonOf(amount: unknown): string {
  return `${formatNumber(Number(amount))}원`;
}

function unitPriceHtml(estimate: EstimateItem): Html {
  if (!isUnitPriceMetaVisible()) return NOTHING;
  const { lines, isEmpty } = deriveEstimateUnitPriceSummary(estimate, getProducts());
  if (isEmpty) return html`<div class="wd-estimate-unit-meta text-muted small mt-1">단가 정보 없음</div>`;
  if (lines.length === 1) return html`<div class="wd-estimate-unit-meta small mt-1">${lines[0]}</div>`;
  const chips = lines.map((line, i) => html`${i ? ' ' : ''}<span class="wd-unit-price-chip">${line}</span>`);
  return html`<div class="wd-estimate-unit-meta small mt-1">${chips}</div>`;
}

function optionsHtml({ options }: EstimateItem): Html {
  if (!options?.length) return html`없음`;
  return html`${options.map((option) => html`<div>${option.name} × ${String(option.quantity)} (${wonOf(amountOf(option))})</div>`)}`;
}

function notesHtml({ notes }: EstimateItem): Html {
  if (!notes) return NOTHING;
  const lines = formatNotesText(notes as string).split('\n').filter(Boolean);
  return html`
    <div class="mb-3 estimate-card-item">
      <span class="estimate-header-notes">비고:</span>
      <div class="estimate-detail-notes">${lines.map((line) => html`<div>${line}</div>`)}</div>
    </div>`;
}

/** 카드의 안쪽. 고치는 중에는 이 부분만 다시 그린다. */
export function cardBodyHtml(estimate: EstimateItem): Html {
  return html`
    <div class="mb-3 estimate-card-item">
      <span class="estimate-header-base">기본 견적:</span>
      <div class="estimate-price mb-1">${wonOf(estimate.basePrice)}</div>
      <div class="estimate-detail-base">${displayNameOf(estimate)}</div>
      ${unitPriceHtml(estimate)}
    </div>
    <div class="mb-3 estimate-card-item">
      <span class="estimate-header-options">추가 옵션 합계:</span>
      <div class="estimate-price mb-1">${wonOf(estimate.additionalPrice)}</div>
      <div class="estimate-detail-options">${optionsHtml(estimate)}</div>
    </div>
    ${notesHtml(estimate)}
    <hr class="my-3">
    <div class="mt-3">
      <small class="text-muted d-block mb-1">항목 합계:</small>
      <div class="estimate-total-price">${wonOf(estimate.totalPrice)}</div>
    </div>`;
}

function actionButton(id: string, look: string, title: string, icon: string): Html {
  return html`<button class="btn btn-sm ${look}" data-estimate-id="${id}" title="${title}"><i class="fas ${icon}"></i></button>`;
}

export function cardHtml(estimate: EstimateItem, index: number): Html {
  const id = String(estimate.id);
  const name = displayNameOf(estimate);
  return html`
    <div class="col-md-6 col-lg-3">
      <div class="card h-100" data-estimate-id="${id}">
        <div class="card-header d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <strong>견적 ${index + 1}</strong>
            <span class="text-muted">·</span>
            <span class="estimate-display-name fw-bold text-truncate" title="${name}">${name}</span>
          </div>
          <div class="estimate-card-actions">
            ${actionButton(id, 'btn-outline-primary edit-estimate-name-btn', '이름 수정', 'fa-pen')}${' '}
            ${actionButton(id, 'btn-outline-primary edit-estimate-btn', '수정', 'fa-edit')}${' '}
            ${actionButton(id, 'btn-outline-secondary copy-estimate-btn', '복사', 'fa-copy')}${' '}
            ${actionButton(id, 'btn-outline-danger delete-estimate-btn', '삭제', 'fa-trash')}
          </div>
        </div>
        <div class="card-body">${cardBodyHtml(estimate)}</div>
      </div>
    </div>`;
}
