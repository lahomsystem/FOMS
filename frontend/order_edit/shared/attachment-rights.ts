/** 첨부를 올리고 지울 수 있는지 가린다. */
import { erpDeleteAttachment } from './attachment-upload';
import {
  erpAttachmentSupportsItemLink,
  erpBuildAttachmentItemOptions,
  erpGetAttachmentById,
  erpLinkAttachmentToItem,
  erpParseAttachmentItemIndex,
} from './attachments';
import { ORDER_ID } from './order-id';

export function erpApplyAttachmentPermissionsFromBootstrap(data) {
    const perms = data && data.attachment_permissions;
    if (!perms || typeof perms !== 'object') {
        window.__erpAttachmentPermissions = null;
        return;
    }
    window.__erpAttachmentPermissions = {
        currentUserId: perms.current_user_id != null ? parseInt(String(perms.current_user_id), 10) : null,
        isAdmin: !!perms.is_admin,
        isOrderManager: !!perms.is_order_manager,
    };
}

// 컨펌 전 도면 한 장 [빼기](2026-12-08) — 서버가 판정한 값(템플릿 data-can-remove-drawing-file)이 켜져 있고 지금 도면(최종 N)인 카드만.
export function erpCanRemoveDrawingAttachment(a) {
    const wrap = document.getElementById('erp-attachments-gallery');
    return !!(wrap && wrap.dataset.canRemoveDrawingFile && a && !a.is_superseded
        && a.drawing_final_rank && a.storage_key && ORDER_ID);
}

export function erpCanDeleteAttachment(attachment) {
    if (!attachment) return false;
    if (typeof attachment.can_delete === 'boolean') return attachment.can_delete;
    const perms = window.__erpAttachmentPermissions;
    if (!perms) return false;
    if (perms.isAdmin || perms.isOrderManager) return true;
    const uid = perms.currentUserId;
    const attUid = attachment.user_id != null ? parseInt(String(attachment.user_id), 10) : null;
    return uid != null && attUid != null && uid === attUid;
}

export function erpSyncAttachmentPreviewActions(attachment) {
    const a = attachment || null;
    const select = document.getElementById('erp-attachment-preview-item-select');
    const unlinkBtn = document.getElementById('erp-attachment-preview-unlink');
    const deleteBtn = document.getElementById('erp-attachment-preview-delete');
    if (!select && !unlinkBtn && !deleteBtn) return;

    const canLinkToItem = !!(a && erpAttachmentSupportsItemLink(a));
    const linkedIndex = a ? erpParseAttachmentItemIndex(a.item_index) : null;

    if (select) {
        select.classList.toggle('d-none', !canLinkToItem);
        select.disabled = !canLinkToItem;
        if (canLinkToItem) {
            select.innerHTML = erpBuildAttachmentItemOptions(a.item_index);
            select.onchange = async function () {
                await erpLinkAttachmentToItem(a.id, this.value);
                const fresh = erpGetAttachmentById(a.id) || Object.assign({}, a, { item_index: this.value || null });
                erpSyncAttachmentPreviewActions(fresh);
            };
        } else {
            select.innerHTML = '';
            select.onchange = null;
        }
    }

    if (unlinkBtn) {
        unlinkBtn.classList.toggle('d-none', !canLinkToItem || linkedIndex === null);
        unlinkBtn.onclick = (!canLinkToItem || linkedIndex === null) ? null : async function () {
            await erpLinkAttachmentToItem(a.id, '');
            const fresh = erpGetAttachmentById(a.id) || Object.assign({}, a, { item_index: null });
            erpSyncAttachmentPreviewActions(fresh);
        };
    }

    if (deleteBtn) {
        const canDelete = erpCanDeleteAttachment(a);
        deleteBtn.classList.toggle('d-none', !a || !canDelete);
        deleteBtn.onclick = (!a || !canDelete) ? null : async function () {
            await erpDeleteAttachment(a.id);
            if (!erpGetAttachmentById(a.id)) {
                const modalEl = document.getElementById('erpAttachmentPreviewModal');
                if (modalEl && window.bootstrap) {
                    bootstrap.Modal.getOrCreateInstance(modalEl).hide();
                }
            }
        };
    }
}
