/** 품목에 딸린 첨부를 올리고 보여 준다. */
import { erpCanDeleteAttachment } from './attachment-rights';
import { erpBuildAttachmentTile, erpIsMobileAttachmentLayout } from './attachment-tile';
import {
  __erpAttachments,
  erpAttachmentsSetStatus,
  erpLoadAttachments,
  erpNormalizeAttachmentCategory,
  erpParseAttachmentItemIndex,
} from './attachments';
import { erpIsMobileFormContext, erpItemAttachmentEmptyText } from './item-row-parts';
import { erpGetItemRows } from './item-rows';
import { ERP_ORDER_ENABLED, ORDER_ID, erpRequireOrderIdOrWarn } from './order-id';
import { escapeHtml } from './words';

export async function erpUploadItemAttachments(itemIndex, files) {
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

    // --- Optimistic UI Start ---
    // 1. UI에 회색 스켈레톤/로딩 카드 먼저 렌더링
    const row = erpGetItemRows()[itemIndex];
    const galleryWrap = row ? row.querySelector('.erp-item-attachments-gallery') : null;
    if (galleryWrap) {
        // 빈 상태 텍스트 제거
        const emptyText = galleryWrap.querySelector('.text-muted');
        if (emptyText && emptyText.textContent.includes('없습니다')) emptyText.remove();

        files.forEach((f, fi) => {
            const uniqueId = 'opt-ul-' + Date.now() + '-' + fi;
            f._optId = uniqueId; // 파일 객체에 임시 ID 부여
            const name = escapeHtml(f.name);
            let previewUrl = '';
            try { previewUrl = URL.createObjectURL(f); } catch (e) { }

            const isMobilePlaceholder = erpIsMobileAttachmentLayout();
            const isVideo = String(f.type || '').startsWith('video/');
            const placeholderHtml = isMobilePlaceholder ? `
<div id="${uniqueId}" class="erp-attachment-tile erp-attachment-tile--pending opacity-75">
    <div class="erp-attachment-tile__media ${isVideo ? 'erp-attachment-tile__media--video' : ''}">
        ${isVideo
                    ? `<i class="fas fa-video"></i><span class="erp-attachment-tile__type"><i class="fas fa-spinner fa-spin"></i></span>`
                    : `<img src="${previewUrl}" alt="${name}" style="filter:grayscale(100%);">`}
    </div>
    <span class="erp-attachment-tile__name">${name}</span>
    <span class="erp-attachment-tile__badge opt-pct">0%</span>
</div>` : `
<div id="${uniqueId}" class="border rounded bg-light p-1 d-flex align-items-center gap-1 opacity-75" style="max-width: 200px;">
<div class="position-relative">
    <img src="${previewUrl}" class="rounded" style="width:40px;height:40px;object-fit:cover;filter:grayscale(100%);">
    <div class="spinner-border spinner-border-sm text-primary position-absolute" style="top:50%;left:50%;margin-top:-0.5rem;margin-left:-0.5rem;" role="status"></div>
</div>
<div class="small text-truncate flex-grow-1" style="max-width: 80px;" title="${name}">${name}</div>
<div class="small text-primary fw-bold pe-2 opt-pct">0%</div>
</div>`;
            galleryWrap.insertAdjacentHTML('beforeend', placeholderHtml);
        });
    }
    // --- Optimistic UI End ---

    erpAttachmentsSetStatus(`제품 항목 ${itemIndex + 1} 첨부 등록 중... (${files.length}개)`);
    const progressWrap = document.getElementById('erp-attachments-progress');
    const progressBar = document.getElementById('erp-attachments-progress-bar');
    if (progressWrap) progressWrap.classList.remove('d-none');
    const totalFiles = files.length;
    let ok = 0;
    const uploadResult = await window.fomsUploadOrderAttachmentsBatch({
        orderId: ORDER_ID,
        files: files,
        folder: `orders/${ORDER_ID}/measurement`,
        category: 'measurement',
        itemIndex: itemIndex,
        useDirectUpload: (typeof USE_DIRECT_UPLOAD !== 'undefined' && USE_DIRECT_UPLOAD),
        onPrepareProgress: function (info) {
            erpAttachmentsSetStatus(`이미지 최적화 중... (${info.done}/${info.total})`);
        },
        onUploadProgress: function (info) {
            if (progressBar) {
                const p = Math.round((info.done / totalFiles) * 100);
                progressBar.style.width = p + '%';
                progressBar.textContent = p + '%';
            }
        },
        onFileDone: function (info) {
            const el = document.getElementById(info.entry.originalFile._optId);
            if (el) {
                const pctSpan = el.querySelector('.opt-pct');
                if (pctSpan) pctSpan.textContent = info.result && info.result.success ? '완료' : '실패';
            }
        }
    });
    ok = uploadResult.ok;
    if (progressWrap) progressWrap.classList.add('d-none');
    if (progressBar) { progressBar.style.width = '0%'; progressBar.textContent = '0%'; }
    erpAttachmentsSetStatus(`제품 항목 ${itemIndex + 1} 첨부 등록 완료: ${ok}/${files.length}`);
    await erpLoadAttachments();
}

export async function erpUploadItemAttachmentsPromptless(inputElement) {
    if (!inputElement || !inputElement.files || inputElement.files.length === 0) return;
    const row = inputElement.closest('.erp-item-row');
    if (!row) return;
    // 행 인덱스 계산
    const rows = Array.from(document.querySelectorAll('.erp-item-row'));
    const itemIndex = rows.indexOf(row);
    if (itemIndex < 0) return;

    await erpUploadItemAttachments(itemIndex, Array.from(inputElement.files));
    inputElement.value = ''; // Reset input to allow triggering change event again with same files
}

export function erpExpandMobileAttachmentSections() {
    if (!erpIsMobileFormContext()) return;
    const items = Array.isArray(__erpAttachments) ? __erpAttachments : [];
    if (!items.length && !(window.erpAsRounds && window.erpAsRounds.count())) return;

    const collapseIds = [
        'erp-mobile-collapse-attachments-body',
    ];
    collapseIds.forEach((bodyId) => {
        const body = document.getElementById(bodyId);
        if (!body || body.classList.contains('show')) return;
        if (typeof window.bootstrap !== 'undefined' && window.bootstrap.Collapse) {
            window.bootstrap.Collapse.getOrCreateInstance(body, { toggle: false }).show();
            return;
        }
        body.classList.add('show');
        const toggle = document.querySelector(`[data-bs-target="#${bodyId}"]`);
        if (toggle) {
            toggle.setAttribute('aria-expanded', 'true');
            const icon = toggle.querySelector('i');
            if (icon) {
                icon.classList.remove('fa-chevron-right');
                icon.classList.add('fa-chevron-down');
            }
        }
    });
}

function erpItemAttachmentLinksForRow(measurementItems, idx, rowCount) {
    const linked = measurementItems.filter((a) => erpParseAttachmentItemIndex(a.item_index) === idx);
    if (linked.length || rowCount !== 1 || idx !== 0) {
        return linked;
    }
    // 단일 제품 행: item_index 미지정(공통) 실측 첨부도 항목 갤러리에 노출
    return measurementItems.filter((a) => erpParseAttachmentItemIndex(a.item_index) === null);
}

export function erpRenderItemAttachmentPanels() {
    const rows = erpGetItemRows();
    const measurementItems = (__erpAttachments || []).filter((a) => erpNormalizeAttachmentCategory(a.category) === 'measurement');
    const isMobileLayout = erpIsMobileAttachmentLayout();
    rows.forEach((row, idx) => {
        const wrap = row.querySelector('.erp-item-attachments-gallery');
        if (!wrap) return;
        wrap.classList.toggle('erp-attachment-tile-grid', isMobileLayout);
        const linked = erpItemAttachmentLinksForRow(measurementItems, idx, rows.length);
        if (!linked.length) {
            wrap.innerHTML = `<div class="small text-muted${isMobileLayout ? ' erp-attachment-empty' : ''}">${erpItemAttachmentEmptyText()}</div>`;
            return;
        }
        wrap.innerHTML = linked.map((a) => {
            if (isMobileLayout) {
                return erpBuildAttachmentTile(a, { showItemBadge: false });
            }
            // PC 40px 칸 = 작은 그림 먼저(없으면 옛 썸네일 · 원본). 눌러 크게 보기는 원본(erpOpenAttachmentPreview).
            const thumb = a.small_url || a.thumbnail_view_url || a.view_url || '';
            const name = escapeHtml(a.filename || '');
            const type = a.file_type || 'file';
            const mediaHtml = type === 'video'
                ? `<button type="button" class="btn btn-light border p-0" style="width:40px;height:40px;"
    title="${name}" onclick="erpOpenAttachmentPreview('${a.id}')"><i class="fas fa-video"></i></button>`
                : type === 'image'
                    ? `<img src="${thumb}" alt="${name}" style="width:40px;height:40px;object-fit:cover;border-radius:4px;cursor:zoom-in;"
    onclick="erpOpenAttachmentPreview('${a.id}')">`
                    : `<button type="button" class="btn btn-light border p-0" style="width:40px;height:40px;"
    title="${name}" onclick="erpOpenAttachmentPreview('${a.id}')"><i class="fas fa-file-alt"></i></button>`;
            return `
<div class="border rounded bg-white p-1 d-flex align-items-center gap-1" style="max-width: 200px;">
${mediaHtml}
<div class="small text-truncate flex-grow-1" style="max-width: 80px;" title="${name}">${name}</div>
<div class="d-flex gap-1">
    <button type="button" class="btn btn-sm btn-outline-secondary" title="공통으로 이동"
        onclick="erpLinkAttachmentToItem('${a.id}', '')">
        <i class="fas fa-unlink"></i>
    </button>
    ${erpCanDeleteAttachment(a) ? `
    <button type="button" class="btn btn-sm btn-outline-danger" title="삭제(공통 첨부에서도 제거)"
        onclick="erpDeleteAttachment('${a.id}')">
        <i class="fas fa-trash"></i>
    </button>` : ''}
</div>
</div>`;
        }).join('');
    });
}
