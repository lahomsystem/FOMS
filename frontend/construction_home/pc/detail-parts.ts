/** 펼친 주문 상세의 모양. */
import { Html, html, NOTHING } from '../../shell/html';
import { addressText, managerText, orDash, plain, priceText, specText, visitText } from './detail-data';
import type { Item, OrderData } from './detail-data';
import { itemsFrame, thumbStrip } from './shared-parts';
import type { Attachment } from './shared-parts';

export const LOADING = html`<div class="text-muted small">로딩 중...</div>`;
export const NOT_LOADED = html`<div class="text-danger small">상세 정보를 불러올 수 없습니다. 새로고침 후 다시 시도하세요.</div>`;
export const FILES_NOT_LOADED = html`<div class="text-danger small">첨부를 불러오지 못했습니다. 다시 펼쳐 재시도할 수 있습니다.</div>`;
const NO_FILES = html`<div class="text-muted small mt-2">첨부 없음</div>`;
const FILES_LOADING = html`<div class="order-detail-attach-loading gap-2 text-muted small py-2"><span class="spinner-border spinner-border-sm" role="status"></span><span class="visually-hidden">불러오는 중</span>불러오는 중…</div>`;

export const failed = (message: string): Html => html`<div class="text-danger small">로드 실패: ${message}</div>`;

export const filesHtml = (orderId: number, list: readonly Attachment[]): Html => (list.length ? thumbStrip(orderId, list) : NO_FILES);

const line = (name: string, value: unknown): Html =>
  html`<div class="mb-3"><strong class="erp-detail-label">${name}:</strong> <span class="erp-detail-value">${plain(value)}</span></div>`;

const itemRow = (name: string, value: Html | string): Html => html`
  <div class="erp-product-items-row">
    <span class="erp-product-items-label">${name}:</span>
    <span class="erp-product-items-value">${value}</span>
  </div>`;

const withBreaks = (value: unknown): Html => new Html(html`${plain(orDash(value))}`.text.replace(/\n/g, '<br>'));

function itemCard(item: Item, head: Html): Html {
  const text = (value: unknown): string => plain(orDash(value));
  return html`
    <div class="erp-product-items-card">${head}
      ${itemRow('제품명', text(item.product_name || item.name))}
      ${itemRow('규격', plain(specText(item)))}
      ${itemRow('내부', text(item.internal))}
      ${itemRow('색상', text(item.color))}
      ${itemRow('옵션', text(item.option_detail || item.options))}
      ${itemRow('손잡이', text(item.handle))}
      ${itemRow('기타', text(item.misc))}
      ${itemRow('추가 입력', withBreaks(item.extra_input))}
      ${itemRow('금액', plain(priceText(item)))}
    </div>`;
}

/** 제품이 둘 이상이면 목록에서 골라 보는 공용 틀에 담는다. 그 틀이 없으면 카드를 모두 늘어놓는다. */
function itemsHtml(items: readonly Item[]): Html {
  if (!items.length) return html`<div class="text-muted mt-3 foms-cons-detail__none">제품 항목 없음</div>`;
  const frame = items.length > 1 ? itemsFrame() : null;
  if (!frame) return html`<div class="erp-product-items-grid mt-3">${items.map((item) => itemCard(item, NOTHING))}</div>`;
  const head = (item: Item, index: number): Html => html`
    <div class="od-md-cardhead">
      <div class="od-md-cardhead__name">${plain(orDash(item.product_name || item.name))}</div>
      ${new Html(frame.nav(index, items.length))}
    </div>`;
  return new Html(frame.render(items, items.map((item, index) => itemCard(item, head(item, index)).text)));
}

const infoCard = (column: string, icon: string, title: string, lines: readonly Html[]): Html => html`
  <div class="${column}">
    <div class="card">
      <div class="card-body">
        <h5 class="card-title fw-bold"><i class="fas ${icon} text-primary"></i> ${title}</h5>
        <div class="erp-detail-text">${lines}</div>
      </div>
    </div>
  </div>`;

const wideCard = (icon: string, title: Html, body: Html): Html => html`
  <div class="col-12">
    <div class="card">
      <div class="card-body">
        <h5 class="card-title fw-bold mb-3"><i class="fas ${icon} text-primary"></i> ${title}</h5>
        ${body}
      </div>
    </div>
  </div>`;

function basicCard({ parties, site }: OrderData): Html {
  return infoCard('col-md-6', 'fa-info-circle', '기본 정보', [
    line('고객명', parties?.customer?.name || '-'),
    line('발주사', parties?.orderer?.name || '-'),
    line('연락처', parties?.customer?.phone || '-'),
    line('주소', addressText(site || {})),
    line('담당자', managerText(parties?.manager)),
  ]);
}

function scheduleCard({ schedule, notes }: OrderData, narrow: boolean): Html {
  const note = (name: string, text: string | undefined): Html => line(name, (text || '').trim() || '-');
  const days = [line('실측일', visitText(schedule?.measurement)), line('시공일', visitText(schedule?.construction))];
  return infoCard(narrow ? 'col-12' : 'col-md-6', 'fa-calendar', '일정 및 특이사항', [
    ...(narrow ? [] : days),
    note('연락특이', notes?.phone_note),
    note('주소특이', notes?.address_note),
    note('실측특이', notes?.measurement_note),
  ]);
}

/** 상세 전체. `files` 가 null 이면 첨부를 아직 읽는 중이다. 좁은 화면은 카드에 이미 적힌 기본 정보와 날짜를 뺀다. */
export function detailHtml(orderId: number, data: OrderData, files: readonly Attachment[] | null, narrow: boolean): Html {
  const count = html`첨부 파일 <span class="badge bg-secondary foms-cons-detail__count" id="order-detail-attachments-count-${orderId}">${files ? `${files.length}개` : '…'}</span>`;
  const slot = html`<div id="order-detail-attachments-slot-${orderId}">${files ? filesHtml(orderId, files) : FILES_LOADING}</div>`;
  return html`
    <div class="row g-3 erp-order-detail">
      ${narrow ? NOTHING : basicCard(data)}
      ${scheduleCard(data, narrow)}
      ${wideCard('fa-box', html`제품 항목`, itemsHtml(data.items || []))}
      ${wideCard('fa-paperclip', count, slot)}
    </div>`;
}
