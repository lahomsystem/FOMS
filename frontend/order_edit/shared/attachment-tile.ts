/** 첨부 하나를 보여 주는 칸을 만든다. */
import { erpCanRemoveDrawingAttachment } from './attachment-rights';
import { erpParseAttachmentItemIndex } from './attachments';
import { erpIsMobileFormContext } from './item-row-parts';
import { ORDER_ID } from './order-id';
import { escapeHtml } from './words';

export function erpIsMobileAttachmentLayout() {
    return erpIsMobileFormContext();
}

function erpBuildAttachmentMediaTile(a) {
    const name = escapeHtml(a.filename || '');
    const type = a.file_type || 'file';
    const thumb = a.thumbnail_view_url || a.view_url || '';
    const viewUrl = a.view_url || thumb || '#';
    const isMobileLayout = erpIsMobileAttachmentLayout();
    // 칸(폰 76px~) = 320px 작은 그림(small_url — 흰 바탕 · 회전 반영, SPEC 2026-11-19)이 먼저. 폰에서 원본을 먼저
    // 쓰던 이유(옛 300px thumb_ 가 흐림, 커밋 3db3688ab)는 작은 그림 길로 풀린다. 그림이 아니면 small_url 이 없다.
    // 눌러 크게 보기는 erpOpenAttachmentPreview 가 view_url(원본)을 쓴다.
    const gridImageSrc = a.small_url || (
        type === 'image' && isMobileLayout
            ? (a.view_url || a.thumbnail_view_url || '')
            : (a.thumbnail_view_url || a.view_url || ''));

    if (type === 'video') {
        return `
<div class="erp-attachment-tile__media erp-attachment-tile__media--video">
    ${thumb ? `<img src="${thumb}" alt="${name}">` : `<video src="${viewUrl}" muted playsinline preload="metadata"></video>`}
    <span class="erp-attachment-tile__type"><i class="fas fa-video"></i></span>
</div>`;
    }
    if (type === 'image') {
        return `
<div class="erp-attachment-tile__media">
    <img src="${gridImageSrc || viewUrl}" alt="${name}" loading="lazy" decoding="async">
</div>`;
    }
    return `
<div class="erp-attachment-tile__media erp-attachment-tile__media--file">
    <i class="fas fa-file-alt"></i>
</div>`;
}

export function erpBuildAttachmentTile(a, options = {}) {
    const name = escapeHtml(a.filename || '첨부');
    const itemIndex = erpParseAttachmentItemIndex(a.item_index);
    const badge = options.showItemBadge && itemIndex !== null ? `<span class="erp-attachment-tile__badge">항목 ${itemIndex + 1}</span>` : '';
    const superseded = a.is_superseded ? ' erp-attachment-tile--superseded' : '';
    const tile = `
<button type="button" class="erp-attachment-tile${superseded}" data-erp-attachment-id="${escapeHtml(String(a.id))}"
    title="${name}" onclick="erpOpenAttachmentPreview('${a.id}')">
    ${erpBuildAttachmentMediaTile(a)}
    <span class="erp-attachment-tile__name">${erpProductionOldName(a, name)}</span>
    ${badge}
    ${erpSupersededBadgeHtml(a)}
    ${erpDrawingFinalBadgeHtml(a)}
    ${erpAsKindBadgeHtml(a)}
</button>`;
    if (!erpCanRemoveDrawingAttachment(a)) return tile;
    // 컨펌 전 도면 [빼기](2026-12-08) — 단추 안에 단추를 둘 수 없어 타일 밖 같은 칸에 둔다(미리보기가 같이 열리지 않는다).
    return `<div class="erp-attachment-tile-cell">${tile}
<button class="btn btn-outline-warning btn-sm text-nowrap erp-attachment-tile-remove" type="button" title="이 도면을 지금 도면 목록에서 뺍니다"
    data-dw-remove-one data-order-id="${ORDER_ID}" data-key="${escapeHtml(String(a.storage_key || ''))}"
    data-filename="${name}">빼기</button>
</div>`;
}

// R4: 새 도면으로 교체된 옛 도면 표시(목록 API include_superseded 가 is_superseded 를 싣는다).
export function erpSupersededBadgeHtml(a) {
    return a && a.is_superseded
        ? '<span class="erp-attachment-superseded-badge" title="새 도면으로 교체된 옛 도면입니다">교체됨</span>'
        : '';
}

// 펜 기록 §5-3: 도면이 바뀌어 따로 남은 '생산' 그림은 이름 칸 글 앞에 서버 글(production_label)을 붙인다. 없으면 이름 그대로.
export function erpProductionOldName(a, name) {
    return a && a.production_old && a.production_label ? `${escapeHtml(String(a.production_label))} · ${name}` : name;
}

// 도면팀 최종본이 있는 주문의 '도면' 행 표시 — 최종본은 "최종 N", 나머지는 "직접 업로드"(2026-10-04).
export function erpDrawingFinalBadgeHtml(a) {
    if (!a || a.is_superseded || !a.drawing_final_total) return '';
    if (a.drawing_final_rank) {
        const label = a.drawing_final_total > 1 ? `최종 ${a.drawing_final_rank}` : '최종';
        return `<span class="erp-attachment-final-badge" title="도면팀이 전달한 최종 도면입니다">${label}</span>`;
    }
    return '<span class="erp-attachment-final-badge erp-attachment-final-badge--manual"'
        + ' title="도면 전달을 거치지 않고 직접 올린 파일입니다">직접 업로드</span>';
}

// ASKIND-01: 사무실이 '도면'으로 올린 AS 그림에만 꼬리표를 붙인다(사진은 표시 없음).
export function erpAsKindBadgeHtml(a) {
    return a && a.category === 'as' && a.as_kind === 'drawing'
        ? '<span class="foms-as-kind-tag" title="사무실이 AS 도면으로 올린 그림입니다">도면</span>'
        : '';
}
