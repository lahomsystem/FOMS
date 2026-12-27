/** 주문 상세를 불러와 그린다. 첨부는 늦게 올 수 있어 자리만 먼저 잡아 두고 나중에 채운다. */
import { html, setHtml, type Html } from '../../shell/html';
import { attachmentsCacheAtInUse, attachmentsCacheInUse, drawingCurrentFilesByOrder, orderDetailLoadGen } from './attachment-list';
import { fillAmounts } from './detail-amounts';
import { drawingCardHtml } from './detail-drawing-card';
import { infoCardsHtml } from './detail-info';
import { itemsHtml } from './detail-items';
import type { AttachmentAnswer, DetailPayload, ItemAttachment, OrderData } from './detail-types';
import { htmlAsWritten } from './html-as-written';
import { lent, lentHtml } from './needed';
import type { OrderId } from './types';

/** 로그인이 풀렸거나 서버가 넘어지면 JSON 이 아니라 화면이 온다. 그때는 `fallback` 을 준다. */
export async function safeJsonFetch<T>(url: string, fallback: T): Promise<T> {
  const r = await fetch(url);
  const ct = r.headers.get('content-type') || '';
  if (!r.ok || !ct.includes('application/json')) {
    if (!r.ok) console.warn('Order detail API non-OK:', url, r.status);
    return fallback;
  }
  try {
    return (await r.json()) as T;
  } catch (e) {
    console.error('JSON parse error for', url, e);
    return fallback;
  }
}

const orderDetailPayloadCache: Record<OrderId, DetailPayload> = {};

/** 상세 내용은 처음 펼칠 때 한 번만 받고, 다음부터는 받아 둔 것을 쓴다. */
async function fetchOrderDetailPayload(orderId: OrderId): Promise<DetailPayload | null> {
  const kept = orderDetailPayloadCache[orderId];
  if (kept) return kept;
  const payload = await safeJsonFetch<DetailPayload | null>(`/api/orders/${orderId}/detail-payload`, null);
  if (payload && payload.success) orderDetailPayloadCache[orderId] = payload;
  return payload;
}

/** 상세가 뜨는 데 걸린 시간을 재는 표시. */
function mark(...names: string[]): void {
  try {
    names.forEach((name) => performance.mark(name));
  } catch {
    // 시간을 못 재도 화면은 그대로 떠야 한다.
  }
}

/** 같은 주문을 다시 불러오면 번호가 오른다. 늦게 온 옛 답은 이 번호로 가려 버린다. */
function nextLoad(orderId: OrderId): number {
  const gen = (orderDetailLoadGen[orderId] || 0) + 1;
  orderDetailLoadGen[orderId] = gen;
  return gen;
}

const patchAttachments = (orderId: OrderId, itemCount: number, gen: number): Promise<void> =>
  lent<(id: OrderId, count: number, load: number) => Promise<void>>('patchOrderDetailAttachments')(orderId, itemCount, gen);

/** 첨부만 못 받은 상세. 이미 그린 내용은 두고 첨부만 다시 받는다. */
async function retryAttachments(container: HTMLElement, orderId: OrderId): Promise<void> {
  const gen = nextLoad(orderId);
  mark('erp-detail-load-start:' + orderId, 'erp-detail-shell:' + orderId);
  container.dataset.attachPhase = 'loading';
  delete container.dataset.attachError;
  await patchAttachments(orderId, Number(container.dataset.itemCount || '0'), gen);
}

/** 함께 온 첨부. 따로 받아야 하면 null 이다. */
function attachmentsOf({ attachments }: DetailPayload): ItemAttachment[] | null {
  if (attachments === undefined) return null;
  if (attachments === null) return [];
  const answer = Array.isArray(attachments) ? { success: true, attachments } : attachments;
  return lent<(answer: AttachmentAnswer) => ItemAttachment[]>('parseAttachmentsPayload')(answer);
}

function attachmentsHtml(orderId: OrderId, attachments: ItemAttachment[] | null): Html {
  if (!attachments) {
    return html`<div class="order-detail-attach-loading gap-2 text-muted small py-2"><span class="spinner-border spinner-border-sm" role="status"></span><span class="visually-hidden">불러오는 중</span>불러오는 중…</div>`;
  }
  if (!(attachments.length > 0)) return html`<div class="text-muted small mt-2">첨부 없음</div>`;
  return lentHtml('buildMainAttachThumbsHtml', orderId, attachments);
}

function roleAssigneesHtml(payload: DetailPayload): Html {
  const resolve = lent<(order: DetailPayload, preloaded: DetailPayload) => unknown>('resolveOrderRoleAssignees');
  return lentHtml('buildOrderRoleAssigneesHtml', resolve(payload, payload));
}

function detailHtml(orderId: OrderId, payload: DetailPayload, sd: OrderData, attachments: ItemAttachment[] | null): Html {
  const products = itemsHtml(orderId, sd.items || [], attachments);
  const files = attachmentsHtml(orderId, attachments);
  return htmlAsWritten`
          <div class="row g-3 erp-order-detail">
            ${infoCardsHtml(sd)}
            ${roleAssigneesHtml(payload)}
            ${drawingCardHtml(orderId, sd)}
            <div class="col-12">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold mb-3"><i class="fas fa-box text-primary"></i> 제품 항목</h5>
                  ${products}
                </div>
              </div>
            </div>
            <div class="col-12">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold mb-3"><i class="fas fa-paperclip text-primary"></i> 첨부 파일 <span class="badge bg-secondary" style="font-size: 1rem;" id="order-detail-attachments-count-${orderId}">${attachments ? attachments.length + '개' : '…'}</span></h5>
                  <div id="order-detail-attachments-slot-${orderId}">${files}</div>
                </div>
              </div>
            </div>
          </div>
        `;
}

async function paint(container: HTMLElement, orderId: OrderId, gen: number): Promise<void> {
  if (!orderDetailPayloadCache[orderId]) container.innerHTML = '<div class="text-muted small">로딩 중...</div>';
  const payload = await fetchOrderDetailPayload(orderId);
  if (!payload || !payload.success) {
    container.innerHTML = '<div class="text-danger small">상세 정보를 불러올 수 없습니다. 새로고침 후 다시 시도하세요.</div>';
    return;
  }
  const sd = payload.structured_data || {};
  const items = sd.items || [];
  drawingCurrentFilesByOrder[orderId] = Array.isArray(sd.drawing_current_files) ? sd.drawing_current_files : [];
  const attachments = attachmentsOf(payload);
  attachmentsCacheInUse()[orderId] = attachments ?? [];
  if (attachments) attachmentsCacheAtInUse()[orderId] = Date.now();

  setHtml(container, detailHtml(orderId, payload, sd, attachments));
  mark('erp-detail-shell:' + orderId);
  container.dataset.itemCount = String(items.length);
  fillAmounts(orderId, sd, items);
  lent<(id: OrderId) => void>('registerOrderDetailDrawingViewerGroups')(orderId);

  if (attachments) {
    container.dataset.loaded = '1';
    container.dataset.attachPhase = 'done';
    return;
  }
  container.dataset.shellLoaded = '1';
  container.dataset.attachPhase = 'loading';
  await patchAttachments(orderId, items.length, gen);
}

export async function loadOrderDetail(orderId: OrderId): Promise<void> {
  const container = document.getElementById(`order-detail-content-${orderId}`);
  if (!container || container.dataset.loaded === '1') return;
  if (container.dataset.shellLoaded === '1') {
    if (container.dataset.attachPhase === 'loading') return;
    if (container.dataset.attachPhase === 'error') {
      await retryAttachments(container, orderId);
      return;
    }
  }
  const gen = nextLoad(orderId);
  mark('erp-detail-load-start:' + orderId);
  try {
    await paint(container, orderId, gen);
  } catch (err) {
    console.error('주문 상세 로드 실패:', err);
    setHtml(container, html`<div class="text-danger small">로드 실패: ${(err as Error).message}</div>`);
  }
}
