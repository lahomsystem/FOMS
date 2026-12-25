/** 주문 상세의 첨부와 담당자를 그리는 함수를 옛 이름으로 내놓고, 첨부를 누르는 일을 건다. */
import { offer } from '../../shell/hub';
import { orderDetailIsImageFile, parseAttachmentsPayload, sanitizeAttachmentUrl } from './detail-files';
import { buildDwAttachPanelHtml } from './detail-item-files';
import { buildOrderRoleAssigneesHtml, erpNormalizeConstructionWorkerNames, resolveOrderRoleAssignees } from './detail-people';
import {
  invalidateOrderDetailRuntimeState, patchOrderDetailAttachments, registerOrderDetailDrawingViewerGroups, resetOrderDetailContainerState,
} from './detail-refill';
import { bindThumbs, buildMainAttachThumbsHtml } from './detail-thumbs';

const OLD_NAMES = {
  parseAttachmentsPayload,
  orderDetailIsImageFile,
  sanitizeAttachmentUrl,
  buildDwAttachPanelHtml,
  buildMainAttachThumbsHtml,
  registerOrderDetailDrawingViewerGroups,
  resetOrderDetailContainerState,
  invalidateOrderDetailRuntimeState,
  erpNormalizeConstructionWorkerNames,
  resolveOrderRoleAssignees,
  buildOrderRoleAssigneesHtml,
  patchOrderDetailAttachments,
};

export function startOrderDetailFragment(): void {
  for (const [name, value] of Object.entries(OLD_NAMES)) offer(name, value, { forOldScripts: true });
  bindThumbs();
}
