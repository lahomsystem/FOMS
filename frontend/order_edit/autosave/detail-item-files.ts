/** 주문 상세의 품목마다 붙는 '실측 첨부 파일' 칸을 그린다. */
import { html, type Html } from '../../shell/html';
import { needed, orderDetailIsImageFile, sanitizeAttachmentUrl } from './detail-files';
import type { DetailFile, OrderId } from './detail-files';

/** onclick 속성 안에 작은따옴표로 감싸 넣을 글. */
const quoted = (text: string): string => `'${text.split("'").join("\\'")}'`;

/** 그림이 아닌 파일을 눌렀을 때 부를 글. */
function openFileCall(file: DetailFile, viewUrl: string, downloadUrl: string): string {
  const fileType = file.file_type ? String(file.file_type) : 'file';
  return `openAttachmentPreviewModal(${file.id || 0}, ${quoted(viewUrl)}, ${quoted(downloadUrl)}, ${quoted(String(file.filename || ''))}, '${fileType}')`;
}

/** 첨부 하나. 그림이면 `nextImage` 로 몇 번째 그림인지 받아 적는다. 눌렀을 때 그 그림부터 넘겨 본다. */
function itemFileHtml(file: DetailFile, groupKey: string, nextImage: () => number): Html {
  needed('escapeHtml'); // 이것이 없는 화면에서는 옛 화면처럼 그리다 멈추고 '불러오지 못했습니다'를 보인다
  const name = file.filename || '';
  const viewUrl = sanitizeAttachmentUrl(file.view_url || file.thumbnail_view_url || '');
  const downloadUrl = sanitizeAttachmentUrl(file.download_url || viewUrl);
  const picture = sanitizeAttachmentUrl(file.thumbnail_view_url || file.view_url || '');
  const isImage = orderDetailIsImageFile(file) && !!picture;
  const data = html`data-group-key="${groupKey}" data-index="${isImage ? nextImage() : 0}" data-view-url="${viewUrl}"
    data-download-url="${downloadUrl}" data-filename="${name}" data-key="${file.key || file.storage_key || ''}"`;
  const tile = isImage
    ? html`<div class="dw-attach-thumb" ${data} onclick="openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index))"><img src="${picture}" alt="${name}"></div>`
    : html`<div class="dw-attach-thumb d-flex align-items-center justify-content-center bg-light text-secondary" ${data} onclick="${openFileCall(file, viewUrl, downloadUrl)}"><i class="fas fa-file-alt"></i></div>`;
  return html`<div>${tile}<div class="dw-attach-name">${name}</div></div>`;
}

export function dwAttachPanel(orderId: OrderId, idx: number, itemAtts: DetailFile[]): Html {
  let images = 0;
  const nextImage = (): number => images++;
  const files = itemAtts.map((file) => itemFileHtml(file, `order_${orderId}_item_${idx}`, nextImage));
  const body = itemAtts.length > 0
    ? html`<div class="dw-attach-grid${itemAtts.length === 1 ? ' dw-attach-grid--single' : ''}">${files}</div>`
    : html`<div class="small text-muted">연결된 실측 첨부 파일이 없습니다.</div>`;
  return html`<div class="dw-attach-panel" id="order-detail-item-attach-${orderId}-${idx}">
    <div class="small fw-semibold text-muted mb-2"><i class="fas fa-image"></i> 실측 첨부 파일</div>${body}</div>`;
}

/** 옛 스크립트는 글로 받아 쓴다. */
export function buildDwAttachPanelHtml(orderId: OrderId, idx: number, itemAtts: DetailFile[]): string {
  return dwAttachPanel(orderId, idx, itemAtts).text;
}
