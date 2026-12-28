/** 먼저 그려 둔 주문 상세에 첨부를 받아 채우고, 다시 열 때 새로 받도록 표시를 지운다. */
import { type Html, setHtml } from '../../shell/html';
import { offer } from '../../shell/hub';
import { needed, orderDetailIsImageFile, page, parseAttachmentsPayload } from './detail-files';
import type { DetailFile, OrderId } from './detail-files';
import { dwAttachPanel } from './detail-item-files';
import { mainAttachThumbs } from './detail-thumbs';

/** 부른 화면이 주문마다 적어 둔 것. */
interface DetailRuntime {
  cache?: Record<OrderId, unknown> | null;
  cacheAt?: Record<OrderId, unknown> | null;
  loadGen?: Record<OrderId, unknown> | null;
  containerPrefix?: string;
}

/** 품목마다 모은 그림을 크게 보기 창이 찾는 이름으로도 걸어 둔다. */
export function registerOrderDetailDrawingViewerGroups(orderId: OrderId): void {
  const viewerGroups = page.__drawingGatewayImageGroups;
  if (viewerGroups === undefined) return;
  page.__orderDetailImageGroups?.[orderId]?.forEach((images, idx) => {
    viewerGroups[`order_${orderId}_item_${idx}`] = images || [];
  });
}

export function resetOrderDetailContainerState(container: HTMLElement | null | undefined): void {
  if (!container) return;
  for (const mark of ['loaded', 'shellLoaded', 'attachPhase', 'attachError', 'itemCount']) delete container.dataset[mark];
}

export function invalidateOrderDetailRuntimeState(orderId: OrderId, runtime: DetailRuntime | null | undefined): void {
  if (!orderId || !runtime) return;
  for (const kept of [runtime.cache, runtime.cacheAt, runtime.loadGen]) {
    if (kept && typeof kept === 'object') delete kept[orderId];
  }
  resetOrderDetailContainerState(document.getElementById((runtime.containerPrefix || 'order-detail-content-') + orderId));
}

function fillTop(orderId: OrderId, files: DetailFile[]): void {
  const count = document.getElementById(`order-detail-attachments-count-${orderId}`);
  if (count) count.textContent = `${files.length}개`;
  const slot = document.getElementById(`order-detail-attachments-slot-${orderId}`);
  if (slot) setHtml(slot, mainAttachThumbs(files));
}

/** 옛 칸을 새로 그린 것으로 바꿔 끼운다. */
function replaceBy(old: HTMLElement, content: Html): void {
  const made = document.createElement('template');
  setHtml(made, content);
  old.replaceWith(made.content);
}

function fillItems(orderId: OrderId, itemCount: number, files: DetailFile[]): void {
  if (page.__orderDetailImageGroups === undefined) offer('__orderDetailImageGroups', {}, { forOldScripts: true });
  const images = needed('__orderDetailImageGroups')[orderId] ||= [];
  for (let idx = 0; idx < itemCount; idx += 1) {
    const mine = files.filter((file) => Number(file.item_index) === idx);
    images[idx] = mine.filter(orderDetailIsImageFile);
    const panel = document.getElementById(`order-detail-item-attach-${orderId}-${idx}`);
    if (panel) replaceBy(panel, dwAttachPanel(orderId, idx, mine));
  }
  registerOrderDetailDrawingViewerGroups(orderId);
}

function markTimes(orderId: OrderId): void {
  try {
    performance.mark(`erp-detail-attach:${orderId}`);
    performance.measure('erp-detail-total', `erp-detail-load-start:${orderId}`, `erp-detail-attach:${orderId}`);
    performance.measure('erp-detail-shell-time', `erp-detail-load-start:${orderId}`, `erp-detail-shell:${orderId}`);
  } catch {
    // 걸린 시간을 재는 것뿐이다. 시작한 때를 적어 두지 않은 화면에서는 재지 못해도 된다.
  }
}

function showFailure(orderId: OrderId, container: HTMLElement): void {
  const slot = document.getElementById(`order-detail-attachments-slot-${orderId}`);
  if (slot) slot.innerHTML = '<div class="text-danger small">첨부를 불러오지 못했습니다. 다시 펼쳐 재시도할 수 있습니다.</div>';
  container.dataset.attachPhase = 'error';
  container.dataset.attachError = '1';
}

/** `gen` 은 이 상세를 몇 번째 여는지다. 받는 사이 다시 열었거나 화면을 떠났으면 아무것도 바꾸지 않는다. */
export async function patchOrderDetailAttachments(orderId: OrderId, itemCount: number, gen: unknown): Promise<void> {
  const container = document.getElementById(`order-detail-content-${orderId}`);
  if (!container) return;
  const reopened = (): boolean => needed('__orderDetailLoadGen')[orderId] !== gen;
  try {
    const answer = await needed('safeJsonFetch')(`/api/orders/${orderId}/attachments`, { success: false, attachments: [] });
    if (reopened() || !container.isConnected) return;
    const files = parseAttachmentsPayload(answer);
    needed('__attachmentsCache')[orderId] = files;
    needed('__attachmentsCacheAt')[orderId] = Date.now();
    fillTop(orderId, files);
    fillItems(orderId, itemCount, files);
    container.dataset.loaded = '1';
    container.dataset.attachPhase = 'done';
    delete container.dataset.shellLoaded;
    delete container.dataset.attachError;
    markTimes(orderId);
  } catch (error) {
    if (reopened()) return;
    console.warn('첨부 로드 실패:', orderId, error);
    showFailure(orderId, container);
  }
}
