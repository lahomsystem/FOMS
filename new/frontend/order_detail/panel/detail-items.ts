/** 상세의 제품 카드. 제품이 여럿이면 왼쪽 목록에서 고른 것만 오른쪽에 보인다. */
import { html, type Html } from '../../shell/html';
import { ask, offer } from '../../shell/hub';
import { amountHtml } from './detail-amounts';
import type { ItemAttachment, OrderItem } from './detail-types';
import { htmlAsWritten } from './html-as-written';
import { lent, lentHtml, madeElsewhere } from './needed';
import type { OrderId } from './types';

/** 목록과 상세를 나란히 그리는 공통 도우미. 못 불러왔으면 카드를 세로로 쌓는다. */
interface ItemsMasterDetail {
  nav(index: number, total: number): string;
  render(items: OrderItem[], cards: string[]): string;
}

type ImageGroups = Record<OrderId, ItemAttachment[][]>;

/** 사진을 크게 볼 때 쓰는 묶음. 첨부를 나중에 채우는 스크립트와 같은 것을 고친다. */
function imageGroups(): ImageGroups {
  const page = window as Window & { __orderDetailImageGroups?: ImageGroups };
  if (!page.__orderDetailImageGroups) offer<ImageGroups>('__orderDetailImageGroups', {}, { forOldScripts: true });
  return page.__orderDetailImageGroups ?? {};
}

const textOf = (value: string | number | null | undefined): string => (value === null || value === undefined ? '' : String(value).trim());

/** 폭 · 깊이 · 높이. 칸이 모두 비었으면 '2400x600x2300' 처럼 한 줄로 적힌 규격을 나눈다. */
function sizeOf(item: OrderItem): string[] {
  const own = [item.spec_width, item.spec_depth, item.spec_height].map((one) => textOf(one || ''));
  const filled = item.spec_width || item.spec_depth || item.spec_height;
  if (filled || !item.spec) return own;
  return String(item.spec).trim().split(/[xX*×]/).map((one) => one.trim());
}

function priceOf({ price }: OrderItem): string {
  if (price === null || price === undefined || price === '') return '';
  return Number(price) ? Number(price).toLocaleString('ko-KR') : String(price);
}

const field = (width: string, label: string, value: string | undefined): Html => htmlAsWritten`<div class="${width}">
                      <label class="form-label mb-1 small text-primary">${label}</label>
                      <input class="form-control form-control-sm" value="${value || '-'}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>`;

function fieldsHtml(item: OrderItem, name: string): Html {
  const [w, d, h] = sizeOf(item);
  return htmlAsWritten`${field('col-12', '제품명', name)}
                    ${field('col-md-3', '규격 W(폭)', w)}
                    ${field('col-md-3', '규격 D(깊이)', d)}
                    ${field('col-md-3', '규격 H(높이)', h)}
                    ${field('col-md-6', '내부', textOf(item.internal))}
                    ${field('col-md-6', '색상', textOf(item.color))}
                    ${field('col-md-6', '옵션', textOf(item.option_detail || item.options))}
                    ${field('col-md-6', '손잡이', textOf(item.handle))}
                    ${field('col-md-6', '기타 / 설치위치', textOf(item.misc))}
                    ${field('col-md-6', '항목 금액(원)', priceOf(item))}`;
}

function cardHtml(item: OrderItem, navHtml: Html, attachHtml: Html): Html {
  const name = textOf(item.product_name || item.name);
  return htmlAsWritten`
            <div class="dw-product-main-card">
              <div class="dw-product-main-head">
                <div class="dw-product-main-name">${name || '-'}</div>
                ${navHtml}
              </div>
              <div class="dw-product-split">
                <div class="dw-product-info-form">
                  <div class="row g-2">
                    ${fieldsHtml(item, name)}
                    <div class="col-12">
                      <label class="form-label mb-1 small text-primary">추가 입력</label>
                      <textarea class="form-control form-control-sm" rows="3" readonly title="클릭하면 값이 복사됩니다.">${textOf(item.extra_input)}</textarea>
                    </div>
                  </div>
                </div>
                ${attachHtml}
              </div>
            </div>`;
}

const waitingHtml = (orderId: OrderId, idx: number): Html =>
  html`<div class="dw-attach-panel dw-attach-panel--loading" id="order-detail-item-attach-${orderId}-${idx}"><div class="small fw-semibold text-muted mb-2"><i class="fas fa-image"></i> 실측 첨부 파일</div><div class="text-muted small py-1"><span class="spinner-border spinner-border-sm me-1" role="status"></span><span class="visually-hidden">불러오는 중</span>불러오는 중…</div></div>`;

/** 제품 하나의 첨부 칸. 크게 볼 사진도 이때 묶어 둔다. */
function itemAttachHtml(orderId: OrderId, idx: number, attachments: ItemAttachment[] | null, group: ItemAttachment[][]): Html {
  if (!attachments) {
    group[idx] = [];
    return waitingHtml(orderId, idx);
  }
  const own = attachments.filter((one) => Number(one.item_index) === idx);
  group[idx] = own.filter(lent<(one: ItemAttachment) => boolean>('orderDetailIsImageFile'));
  return lentHtml('buildDwAttachPanelHtml', orderId, idx, own);
}

/** `attachments` 가 null 이면 아직 받는 중이다. */
export function itemsHtml(orderId: OrderId, items: OrderItem[], attachments: ItemAttachment[] | null): Html {
  if (!(items.length > 0)) return html`<div class="text-muted mt-3">제품 항목 없음</div>`;
  const masterDetail = items.length > 1 ? ask<ItemsMasterDetail>('FomsOrderItemsMD') : null;
  const group: ItemAttachment[][] = [];
  imageGroups()[orderId] = group;
  const cards: Html[] = [];
  items.forEach((item, idx) => {
    const attachHtml = itemAttachHtml(orderId, idx, attachments, group);
    const navHtml = masterDetail ? madeElsewhere(masterDetail.nav(idx, items.length)) : html`<span class="badge bg-light text-dark border">항목 ${idx + 1}</span>`;
    cards.push(cardHtml(item, navHtml, attachHtml));
  });
  const listed = masterDetail ? madeElsewhere(masterDetail.render(items, cards.map((card) => card.text))) : html`<div class="mt-2">${cards}</div>`;
  return html`${listed}${amountHtml(orderId)}`;
}
