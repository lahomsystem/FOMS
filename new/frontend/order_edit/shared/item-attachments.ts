/** 품목에 딸린 첨부를 올리고 보여 준다. */
import { html, type Html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { addPendingTiles, openUploadBar, sendFiles } from './attachment-pending';
import { erpCanDeleteAttachment } from './attachment-rights';
import { erpBuildAttachmentTile, erpIsMobileAttachmentLayout } from './attachment-tile';
import {
  type Attachment,
  asRounds,
  erpAttachments,
  erpAttachmentsSetStatus,
  erpLoadAttachments,
  erpNormalizeAttachmentCategory,
  erpParseAttachmentItemIndex,
} from './attachments';
import { htmlAsWritten } from './html-as-written';
import { erpIsMobileFormContext, erpItemAttachmentEmptyText } from './item-row-parts';
import { erpGetItemRows } from './item-rows';
import { ERP_ORDER_ENABLED, ORDER_ID, erpRequireOrderIdOrWarn } from './order-id';

interface CollapseKit {
    Collapse?: { getOrCreateInstance(element: Element, options: { toggle: boolean }): { show(): void } };
}

const pendingCard = (id: string, name: string, picture: string): Html => htmlAsWritten`
<div id="${id}" class="border rounded bg-light p-1 d-flex align-items-center gap-1 opacity-75" style="max-width: 200px;">
<div class="position-relative">
    <img src="${picture}" class="rounded" style="width:40px;height:40px;object-fit:cover;filter:grayscale(100%);">
    <div class="spinner-border spinner-border-sm text-primary position-absolute" style="top:50%;left:50%;margin-top:-0.5rem;margin-left:-0.5rem;" role="status"></div>
</div>
<div class="small text-truncate flex-grow-1" style="max-width: 80px;" title="${name}">${name}</div>
<div class="small text-primary fw-bold pe-2 opt-pct">0%</div>
</div>`;

function showPending(itemIndex: number, files: File[]): void {
    const gallery = erpGetItemRows()[itemIndex]?.querySelector('.erp-item-attachments-gallery');
    if (!gallery) return;
    const emptyText = gallery.querySelector('.text-muted');
    if (emptyText?.textContent?.includes('없습니다')) emptyText.remove();
    addPendingTiles(files, { gallery, where: 'beforeend', idPrefix: 'opt-ul-', gray: '100%', pcTile: pendingCard });
}

export async function erpUploadItemAttachments(itemIndex: number, files: File[]): Promise<void> {
    if (!ERP_ORDER_ENABLED) return;
    if (!Number.isInteger(itemIndex) || itemIndex < 0) {
        erpAttachmentsSetStatus('유효한 제품 항목을 찾지 못했습니다.', true);
        return;
    }
    const targetId = await erpRequireOrderIdOrWarn('제품 첨부 업로드:');
    if (!targetId) {
        return;
    }
    if (!Array.isArray(files) || !files.length) {
        erpAttachmentsSetStatus('업로드할 파일을 선택하세요.', true);
        return;
    }

    showPending(itemIndex, files);
    erpAttachmentsSetStatus(`제품 항목 ${itemIndex + 1} 첨부 등록 중... (${files.length}개)`);
    const bar = openUploadBar();
    const { ok } = await sendFiles({
        orderId: ORDER_ID,
        files,
        folder: `orders/${ORDER_ID}/measurement`,
        category: 'measurement',
        itemIndex,
    }, files.length, bar);
    bar.close();
    erpAttachmentsSetStatus(`제품 항목 ${itemIndex + 1} 첨부 등록 완료: ${ok}/${files.length}`);
    await erpLoadAttachments();
}

export async function erpUploadItemAttachmentsPromptless(inputElement: HTMLInputElement | null | undefined): Promise<void> {
    if (!inputElement || !inputElement.files || inputElement.files.length === 0) return;
    const row = inputElement.closest('.erp-item-row');
    if (!row) return;
    const rows = Array.from(document.querySelectorAll('.erp-item-row'));
    const itemIndex = rows.indexOf(row);
    if (itemIndex < 0) return;

    await erpUploadItemAttachments(itemIndex, Array.from(inputElement.files));
    inputElement.value = ''; // 같은 파일을 다시 골라도 올라가게 비운다.
}

export function erpExpandMobileAttachmentSections(): void {
    if (!erpIsMobileFormContext()) return;
    if (!erpAttachments.length && !asRounds()?.count()) return;

    const bodyId = 'erp-mobile-collapse-attachments-body';
    const body = document.getElementById(bodyId);
    if (!body || body.classList.contains('show')) return;
    const Collapse = ask<CollapseKit>('bootstrap')?.Collapse;
    if (Collapse) {
        Collapse.getOrCreateInstance(body, { toggle: false }).show();
        return;
    }
    body.classList.add('show');
    const toggle = document.querySelector(`[data-bs-target="#${bodyId}"]`);
    if (!toggle) return;
    toggle.setAttribute('aria-expanded', 'true');
    const icon = toggle.querySelector('i');
    if (!icon) return;
    icon.classList.remove('fa-chevron-right');
    icon.classList.add('fa-chevron-down');
}

function erpItemAttachmentLinksForRow(measurementItems: Attachment[], idx: number, rowCount: number): Attachment[] {
    const linked = measurementItems.filter((a) => erpParseAttachmentItemIndex(a.item_index) === idx);
    if (linked.length || rowCount !== 1 || idx !== 0) {
        return linked;
    }
    // 품목이 하나뿐이면 품목을 고르지 않은 실측 첨부도 그 품목에 보여 준다.
    return measurementItems.filter((a) => erpParseAttachmentItemIndex(a.item_index) === null);
}

/** PC 품목 줄의 작은 그림. 누르면 원본을 크게 보여 준다. */
function rowPicture(a: Attachment, name: string): Html {
    if (a.file_type === 'image') {
        return htmlAsWritten`<img src="${a.small_url || a.thumbnail_view_url || a.view_url || ''}" alt="${name}" style="width:40px;height:40px;object-fit:cover;border-radius:4px;cursor:zoom-in;"
    onclick="erpOpenAttachmentPreview('${String(a.id)}')">`;
    }
    const icon = a.file_type === 'video' ? 'fa-video' : 'fa-file-alt';
    return htmlAsWritten`<button type="button" class="btn btn-light border p-0" style="width:40px;height:40px;"
    title="${name}" onclick="erpOpenAttachmentPreview('${String(a.id)}')"><i class="fas ${icon}"></i></button>`;
}

function rowCard(a: Attachment): Html {
    const name = a.filename || '';
    return htmlAsWritten`
<div class="border rounded bg-white p-1 d-flex align-items-center gap-1" style="max-width: 200px;">
${rowPicture(a, name)}
<div class="small text-truncate flex-grow-1" style="max-width: 80px;" title="${name}">${name}</div>
<div class="d-flex gap-1">
    <button type="button" class="btn btn-sm btn-outline-secondary" title="공통으로 이동"
        onclick="erpLinkAttachmentToItem('${a.id}', '')">
        <i class="fas fa-unlink"></i>
    </button>
    ${erpCanDeleteAttachment(a) ? htmlAsWritten`
    <button type="button" class="btn btn-sm btn-outline-danger" title="삭제(공통 첨부에서도 제거)"
        onclick="erpDeleteAttachment('${a.id}')">
        <i class="fas fa-trash"></i>
    </button>` : ''}
</div>
</div>`;
}

export function erpRenderItemAttachmentPanels(): void {
    const rows = erpGetItemRows();
    const measurementItems = erpAttachments.filter((a) => erpNormalizeAttachmentCategory(a.category) === 'measurement');
    const isMobileLayout = erpIsMobileAttachmentLayout();
    rows.forEach((row, idx) => {
        const wrap = row.querySelector('.erp-item-attachments-gallery');
        if (!wrap) return;
        wrap.classList.toggle('erp-attachment-tile-grid', isMobileLayout);
        const linked = erpItemAttachmentLinksForRow(measurementItems, idx, rows.length);
        if (!linked.length) {
            setHtml(wrap, html`<div class="small text-muted${isMobileLayout ? ' erp-attachment-empty' : ''}">${erpItemAttachmentEmptyText()}</div>`);
            return;
        }
        setHtml(wrap, html`${linked
            .map((a) => (isMobileLayout ? erpBuildAttachmentTile(a, { showItemBadge: false }) : rowCard(a)))}`);
    });
}
