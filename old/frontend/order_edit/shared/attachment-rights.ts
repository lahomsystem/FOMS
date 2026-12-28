/** 첨부를 올리고 지울 수 있는지 가린다. */
import { setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { erpDeleteAttachment } from './attachment-upload';
import {
  type Attachment,
  erpAttachmentSupportsItemLink,
  erpBuildAttachmentItemOptions,
  erpGetAttachmentById,
  erpLinkAttachmentToItem,
  erpParseAttachmentItemIndex,
} from './attachments';
import { ORDER_ID } from './order-id';

interface Permissions {
    currentUserId: number | null;
    isAdmin: boolean;
    isOrderManager: boolean;
}

/** 주문 내용과 함께 오는 답 가운데 첨부 권한 칸. */
export interface PermissionsAnswer {
    attachment_permissions?: {
        current_user_id?: number | string | null;
        is_admin?: boolean;
        is_order_manager?: boolean;
    } | null;
}

interface Bootstrap {
    Modal: { getOrCreateInstance(element: Element): { hide(): void } };
}

declare global {
    interface Window {
        __erpAttachmentPermissions?: Permissions | null;
    }
}

export function erpApplyAttachmentPermissionsFromBootstrap(data: PermissionsAnswer | null | undefined): void {
    const perms = data && data.attachment_permissions;
    if (!perms || typeof perms !== 'object') {
        window.__erpAttachmentPermissions = null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        return;
    }
    window.__erpAttachmentPermissions = { // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        currentUserId: perms.current_user_id != null ? parseInt(String(perms.current_user_id), 10) : null,
        isAdmin: !!perms.is_admin,
        isOrderManager: !!perms.is_order_manager,
    };
}

/** 컨펌 전에 이 도면 한 장을 뺄 수 있는지. 서버가 빼도 된다고 화면에 적어 두었고, 지금 쓰는 최종 도면일 때만 된다. */
export function erpCanRemoveDrawingAttachment(a: Attachment | null | undefined): boolean {
    const wrap = document.getElementById('erp-attachments-gallery');
    return !!(wrap && wrap.dataset.canRemoveDrawingFile && a && !a.is_superseded
        && a.drawing_final_rank && a.storage_key && ORDER_ID);
}

export function erpCanDeleteAttachment(attachment: Attachment | null | undefined): boolean {
    if (!attachment) return false;
    if (typeof attachment.can_delete === 'boolean') return attachment.can_delete;
    const perms = window.__erpAttachmentPermissions;
    if (!perms) return false;
    if (perms.isAdmin || perms.isOrderManager) return true;
    const uid = perms.currentUserId;
    const attUid = attachment.user_id != null ? parseInt(String(attachment.user_id), 10) : null;
    return uid != null && attUid != null && uid === attUid;
}

/** 품목을 고르는 칸. 품목에 이을 수 없는 첨부면 감춘다. */
function syncItemSelect(select: HTMLSelectElement, linkable: Attachment | null): void {
    select.classList.toggle('d-none', !linkable);
    select.disabled = !linkable;
    if (!linkable) {
        select.innerHTML = '';
        select.onchange = null;
        return;
    }
    setHtml(select, erpBuildAttachmentItemOptions(linkable.item_index));
    select.onchange = async () => {
        await erpLinkAttachmentToItem(linkable.id, select.value);
        erpSyncAttachmentPreviewActions(
            erpGetAttachmentById(linkable.id) || { ...linkable, item_index: select.value || null },
        );
    };
}

function syncUnlinkButton(button: HTMLElement, linkable: Attachment | null): void {
    const linked = linkable && erpParseAttachmentItemIndex(linkable.item_index) !== null ? linkable : null;
    button.classList.toggle('d-none', !linked);
    button.onclick = linked && (async () => {
        await erpLinkAttachmentToItem(linked.id, '');
        erpSyncAttachmentPreviewActions(erpGetAttachmentById(linked.id) || { ...linked, item_index: null });
    });
}

function syncDeleteButton(button: HTMLElement, a: Attachment | null): void {
    const removable = erpCanDeleteAttachment(a) ? a : null;
    button.classList.toggle('d-none', !removable);
    button.onclick = removable && (async () => {
        await erpDeleteAttachment(removable.id);
        if (erpGetAttachmentById(removable.id)) return;
        const modalEl = document.getElementById('erpAttachmentPreviewModal');
        const bootstrap = ask<Bootstrap>('bootstrap');
        if (modalEl && bootstrap) bootstrap.Modal.getOrCreateInstance(modalEl).hide();
    });
}

/** 크게 보는 창의 품목 고르기 · 연결 풀기 · 삭제 단추를 지금 보는 첨부에 맞춘다. 첨부가 없으면 모두 감춘다. */
export function erpSyncAttachmentPreviewActions(attachment: Attachment | null | undefined): void {
    const a = attachment || null;
    const select = document.querySelector<HTMLSelectElement>('#erp-attachment-preview-item-select');
    const unlinkBtn = document.getElementById('erp-attachment-preview-unlink');
    const deleteBtn = document.getElementById('erp-attachment-preview-delete');
    const linkable = erpAttachmentSupportsItemLink(a) ? a : null;
    if (select) syncItemSelect(select, linkable);
    if (unlinkBtn) syncUnlinkButton(unlinkBtn, linkable);
    if (deleteBtn) syncDeleteButton(deleteBtn, a);
}
