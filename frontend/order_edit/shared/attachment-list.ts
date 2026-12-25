/** 첨부 목록을 그린다. */
import { erpCanDeleteAttachment, erpCanRemoveDrawingAttachment } from './attachment-rights';
import {
  erpAsKindBadgeHtml,
  erpBuildAttachmentTile,
  erpDrawingFinalBadgeHtml,
  erpIsMobileAttachmentLayout,
  erpProductionOldName,
  erpSupersededBadgeHtml,
} from './attachment-tile';
import {
  ERP_ATTACHMENT_CATEGORY_LABELS,
  __erpAttachments,
  erpAttachmentSupportsItemLink,
  erpBuildAttachmentItemOptions,
  erpCountCurrentAttachments,
  erpNormalizeAttachmentCategory,
} from './attachments';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { ORDER_ID } from './order-id';
import { escapeHtml } from './words';

export function erpRenderAttachments() {
    const wrap = document.getElementById('erp-attachments-gallery');
    if (!wrap) return;
    const items = Array.isArray(__erpAttachments) ? __erpAttachments : [];
    const isMobileLayout = erpIsMobileAttachmentLayout();
    const hasAsRounds = !!(window.erpAsRounds && window.erpAsRounds.count());  // 도면팀 AS 도면(erp-order-as-rounds.js)
    wrap.classList.toggle('erp-attachment-tile-grid', isMobileLayout);
    if (!items.length && !hasAsRounds) {
        wrap.innerHTML = `<div class="col-12 erp-attachment-empty">
<div class="small text-muted">첨부된 파일이 없습니다.</div>
</div>`;
        erpRenderItemAttachmentPanels();
        return;
    }

    const grouped = { measurement: [], drawing: [], construction: [], as: [], production: [] };
    items.forEach((a) => {
        const key = erpNormalizeAttachmentCategory(a.category);
        grouped[key].push(Object.assign({}, a, { category: key }));
    });

    const order = ['measurement', 'drawing', 'construction', 'as', 'production'];

    if (isMobileLayout) {
        const sections = order
            .map((key) => ({ key, list: grouped[key] || [] }))
            .filter((section) => section.list.length > 0 || (section.key === 'as' && hasAsRounds));
        if (!sections.length) {
            wrap.innerHTML = `<div class="erp-attachment-empty small text-muted">첨부된 파일이 없습니다.</div>`;
            erpRenderItemAttachmentPanels();
            return;
        }
        wrap.innerHTML = sections.map(({ key, list }) => {
            const label = ERP_ATTACHMENT_CATEGORY_LABELS[key] || key;
            if (key === 'as' && hasAsRounds) return window.erpAsRounds.sectionHtml(label, list);
            return `
<div class="erp-attachment-group-header">
    <div class="fw-semibold">${label}</div>
    <span class="badge bg-primary">${erpCountCurrentAttachments(list)}</span>
</div>
${list.map((a) => erpBuildAttachmentTile(a, { showItemBadge: erpAttachmentSupportsItemLink(a) })).join('')}
`;
        }).join('');
        erpRenderItemAttachmentPanels();
        return;
    }

    const renderCard = (a) => {
        const name = escapeHtml(a.filename || '');
        const type = a.file_type || 'file';
        const thumb = a.thumbnail_view_url || a.view_url;
        const viewUrl = a.view_url || '#';
        const downloadUrl = a.download_url || '#';

        const mediaHtml = (type === 'video')
            ? `<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
<video src="${viewUrl}" controls preload="metadata" style="width:100%;height:100%;"></video>
</div>`
            : (type === 'image')
                ? `<img src="${thumb}" alt="${name}" class="img-fluid rounded"
style="max-height: 220px; cursor: zoom-in; background:#fff; padding:4px;"
onclick="erpOpenAttachmentPreview('${a.id}')">`
                : `<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light"
style="height: 220px;">
<i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>
<div class="small text-muted text-center px-2">문서 파일</div>
</div>`;

        return `
<div class="col-md-4 col-sm-6 col-12">
<div class="card h-100${a.is_superseded ? ' erp-attachment-card--superseded' : ''}">
    <div class="card-body p-2">
        ${erpSupersededBadgeHtml(a)}
        ${erpDrawingFinalBadgeHtml(a)}
        ${erpAsKindBadgeHtml(a)}
        ${mediaHtml}
        ${erpAttachmentSupportsItemLink(a) ? `
        <div class="mt-2">
            <label class="form-label mb-1 small text-muted">제품 연결</label>
            <select class="form-select form-select-sm" onchange="erpLinkAttachmentToItem('${a.id}', this.value)">
                ${erpBuildAttachmentItemOptions(a.item_index)}
            </select>
        </div>
        ` : ''}
        <div class="d-flex justify-content-between align-items-center mt-2">
            <div class="small text-truncate" title="${name}" style="max-width: 70%;">${erpProductionOldName(a, name)}</div>
            <div class="btn-group btn-group-sm">
                <button class="btn btn-outline-secondary" type="button" title="미리보기"
                    onclick="erpOpenAttachmentPreview('${a.id}')">
                    <i class="fas fa-eye"></i>
                </button>
                <a class="btn btn-outline-primary" href="${downloadUrl}" title="다운로드" target="_blank"
                    rel="noopener">
                    <i class="fas fa-download"></i>
                </a>
                ${erpCanRemoveDrawingAttachment(a) ? `
                <button class="btn btn-outline-warning text-nowrap" type="button" title="이 도면을 지금 도면 목록에서 뺍니다"
                    data-dw-remove-one data-order-id="${ORDER_ID}" data-key="${escapeHtml(String(a.storage_key || ''))}"
                    data-filename="${name}">빼기</button>` : ''}
                ${erpCanDeleteAttachment(a) ? `
                <button class="btn btn-outline-danger" type="button" title="삭제"
                    onclick="erpDeleteAttachment('${a.id}')">
                    <i class="fas fa-trash"></i>
                </button>` : ''}
            </div>
        </div>
    </div>
</div>
</div>
`;
    };

    wrap.innerHTML = order.map((key) => {
        const list = grouped[key] || [];
        const label = ERP_ATTACHMENT_CATEGORY_LABELS[key] || key;
        if (key === 'as' && hasAsRounds) return window.erpAsRounds.sectionHtml(label, list);
        if (!list.length && key === 'production') return '';  // '생산'은 그림이 있을 때만(빈 무리를 그리지 않는다)
        if (!list.length) {
            return `
<div class="col-12">
<div class="d-flex justify-content-between align-items-center mb-1 mt-2">
    <div class="fw-semibold">${label}</div>
    <span class="badge bg-light text-dark">0</span>
</div>
<div class="small text-muted border rounded p-2 bg-light">첨부된 파일이 없습니다.</div>
</div>
`;
        }
        return `
<div class="col-12">
<div class="d-flex justify-content-between align-items-center mb-1 mt-2">
    <div class="fw-semibold">${label}</div>
    <span class="badge bg-primary">${erpCountCurrentAttachments(list)}</span>
</div>
</div>
${list.map(renderCard).join('')}
`;
    }).join('');
    erpRenderItemAttachmentPanels();
}
