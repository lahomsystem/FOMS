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
  type Attachment,
  type AttachmentCategory,
  asRounds,
  ERP_ATTACHMENT_CATEGORY_LABELS,
  erpAttachments,
  erpAttachmentSupportsItemLink,
  erpBuildAttachmentItemOptions,
  erpCountCurrentAttachments,
  erpNormalizeAttachmentCategory,
} from './attachments';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { ORDER_ID } from './order-id';
import { escapeHtml } from './words';

type Groups = Record<AttachmentCategory, Attachment[]>;
type Rounds = NonNullable<ReturnType<typeof asRounds>>;

/** 화면에 보이는 차례. */
const ORDER: AttachmentCategory[] = ['measurement', 'drawing', 'construction', 'as', 'production'];

const EMPTY = `<div class="col-12 erp-attachment-empty">
<div class="small text-muted">첨부된 파일이 없습니다.</div>
</div>`;

function groupByCategory(items: Attachment[]): Groups {
    const groups: Groups = { measurement: [], drawing: [], construction: [], as: [], production: [] };
    items.forEach((a) => {
        const key = erpNormalizeAttachmentCategory(a.category);
        groups[key].push(Object.assign({}, a, { category: key }));
    });
    return groups;
}

function mobileGroup(key: AttachmentCategory, list: Attachment[], rounds: Rounds | null): string {
    const label = ERP_ATTACHMENT_CATEGORY_LABELS[key];
    if (key === 'as' && rounds) return rounds.sectionHtml(label, list);
    if (!list.length) return '';
    return `
<div class="erp-attachment-group-header">
    <div class="fw-semibold">${label}</div>
    <span class="badge bg-primary">${erpCountCurrentAttachments(list)}</span>
</div>
${list.map((a) => erpBuildAttachmentTile(a, { showItemBadge: erpAttachmentSupportsItemLink(a) })).join('')}
`;
}

function cardPicture(a: Attachment, name: string): string {
    if (a.file_type === 'video') {
        return `<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
<video src="${a.view_url || '#'}" controls preload="metadata" style="width:100%;height:100%;"></video>
</div>`;
    }
    if (a.file_type === 'image') {
        return `<img src="${a.thumbnail_view_url || a.view_url}" alt="${name}" class="img-fluid rounded"
style="max-height: 220px; cursor: zoom-in; background:#fff; padding:4px;"
onclick="erpOpenAttachmentPreview('${a.id}')">`;
    }
    return `<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light"
style="height: 220px;">
<i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>
<div class="small text-muted text-center px-2">문서 파일</div>
</div>`;
}

function cardButtons(a: Attachment, name: string): string {
    return `
            <div class="btn-group btn-group-sm">
                <button class="btn btn-outline-secondary" type="button" title="미리보기"
                    onclick="erpOpenAttachmentPreview('${a.id}')">
                    <i class="fas fa-eye"></i>
                </button>
                <a class="btn btn-outline-primary" href="${a.download_url || '#'}" title="다운로드" target="_blank"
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
            </div>`;
}

function card(a: Attachment): string {
    const name = escapeHtml(a.filename || '');
    return `
<div class="col-md-4 col-sm-6 col-12">
<div class="card h-100${a.is_superseded ? ' erp-attachment-card--superseded' : ''}">
    <div class="card-body p-2">
        ${erpSupersededBadgeHtml(a)}
        ${erpDrawingFinalBadgeHtml(a)}
        ${erpAsKindBadgeHtml(a)}
        ${cardPicture(a, name)}
        ${erpAttachmentSupportsItemLink(a) ? `
        <div class="mt-2">
            <label class="form-label mb-1 small text-muted">제품 연결</label>
            <select class="form-select form-select-sm" onchange="erpLinkAttachmentToItem('${a.id}', this.value)">
                ${erpBuildAttachmentItemOptions(a.item_index)}
            </select>
        </div>
        ` : ''}
        <div class="d-flex justify-content-between align-items-center mt-2">
            <div class="small text-truncate" title="${name}" style="max-width: 70%;">${erpProductionOldName(a, name)}</div>${cardButtons(a, name)}
        </div>
    </div>
</div>
</div>
`;
}

function pcGroup(key: AttachmentCategory, list: Attachment[], rounds: Rounds | null): string {
    const label = ERP_ATTACHMENT_CATEGORY_LABELS[key];
    if (key === 'as' && rounds) return rounds.sectionHtml(label, list);
    if (!list.length && key === 'production') return '';  // 생산은 그림이 있을 때만 보인다.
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
${list.map(card).join('')}
`;
}

function galleryHtml(items: Attachment[], isMobileLayout: boolean): string {
    const found = asRounds();
    const rounds = found?.count() ? found : null;
    if (!items.length && !rounds) return EMPTY;
    const groups = groupByCategory(items);
    const group = isMobileLayout ? mobileGroup : pcGroup;
    return ORDER.map((key) => group(key, groups[key], rounds)).join('');
}

export function erpRenderAttachments(): void {
    const wrap = document.getElementById('erp-attachments-gallery');
    if (!wrap) return;
    const isMobileLayout = erpIsMobileAttachmentLayout();
    wrap.classList.toggle('erp-attachment-tile-grid', isMobileLayout);
    wrap.innerHTML = galleryHtml(erpAttachments, isMobileLayout);
    erpRenderItemAttachmentPanels();
}
