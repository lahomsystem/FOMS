/** 첨부 하나를 보여 주는 칸을 만든다. */
import { html, type Html, NOTHING } from '../../shell/html';
import { erpCanRemoveDrawingAttachment } from './attachment-rights';
import { type Attachment, erpParseAttachmentItemIndex } from './attachments';
import { htmlAsWritten } from './html-as-written';
import { erpIsMobileFormContext } from './item-row-parts';
import { ORDER_ID } from './order-id';

export function erpIsMobileAttachmentLayout(): boolean {
    return erpIsMobileFormContext();
}

/** 칸에 넣을 그림. 줄인 그림이 있으면 그것을 쓰고, 없으면 폰에서는 흐려 보이지 않게 원본부터 찾는다. */
function pictureInTile(a: Attachment): string {
    const rest = erpIsMobileAttachmentLayout()
        ? [a.view_url, a.thumbnail_view_url]
        : [a.thumbnail_view_url, a.view_url];
    return [a.small_url, ...rest].find(Boolean) || '#';
}

function erpBuildAttachmentMediaTile(a: Attachment): Html {
    const name = a.filename || '';
    const type = a.file_type || 'file';
    const thumb = a.thumbnail_view_url || a.view_url || '';

    if (type === 'video') {
        return htmlAsWritten`
<div class="erp-attachment-tile__media erp-attachment-tile__media--video">
    ${thumb ? html`<img src="${thumb}" alt="${name}">` : html`<video src="${a.view_url || '#'}" muted playsinline preload="metadata"></video>`}
    <span class="erp-attachment-tile__type"><i class="fas fa-video"></i></span>
</div>`;
    }
    if (type === 'image') {
        return htmlAsWritten`
<div class="erp-attachment-tile__media">
    <img src="${pictureInTile(a)}" alt="${name}" loading="lazy" decoding="async">
</div>`;
    }
    return htmlAsWritten`
<div class="erp-attachment-tile__media erp-attachment-tile__media--file">
    <i class="fas fa-file-alt"></i>
</div>`;
}

export function erpBuildAttachmentTile(a: Attachment, options: { showItemBadge?: boolean } = {}): Html {
    const name = a.filename || '첨부';
    const itemIndex = erpParseAttachmentItemIndex(a.item_index);
    const badge = options.showItemBadge && itemIndex !== null ? html`<span class="erp-attachment-tile__badge">항목 ${itemIndex + 1}</span>` : '';
    const superseded = a.is_superseded ? ' erp-attachment-tile--superseded' : '';
    const tile = htmlAsWritten`
<button type="button" class="erp-attachment-tile${superseded}" data-erp-attachment-id="${String(a.id)}"
    title="${name}" onclick="erpOpenAttachmentPreview('${String(a.id)}')">
    ${erpBuildAttachmentMediaTile(a)}
    <span class="erp-attachment-tile__name">${erpProductionOldName(a, name)}</span>
    ${badge}
    ${erpSupersededBadgeHtml(a)}
    ${erpDrawingFinalBadgeHtml(a)}
    ${erpAsKindBadgeHtml(a)}
</button>`;
    if (!erpCanRemoveDrawingAttachment(a)) return tile;
    // 단추 안에는 단추를 둘 수 없어 [빼기]는 옆에 둔다. 그래야 눌렀을 때 크게 보기가 함께 열리지 않는다.
    return htmlAsWritten`<div class="erp-attachment-tile-cell">${tile}
<button class="btn btn-outline-warning btn-sm text-nowrap erp-attachment-tile-remove" type="button" title="이 도면을 지금 도면 목록에서 뺍니다"
    data-dw-remove-one data-order-id="${ORDER_ID}" data-key="${String(a.storage_key || '')}"
    data-filename="${name}">빼기</button>
</div>`;
}

/** 새 도면으로 교체된 옛 도면에 붙이는 꼬리표. */
export function erpSupersededBadgeHtml(a: Attachment | null | undefined): Html {
    return a && a.is_superseded
        ? html`<span class="erp-attachment-superseded-badge" title="새 도면으로 교체된 옛 도면입니다">교체됨</span>`
        : NOTHING;
}

/** 도면이 바뀌어 따로 남은 생산 그림은 이름 앞에 서버가 준 글을 붙인다. */
export function erpProductionOldName(a: Attachment | null | undefined, name: string): Html {
    return a && a.production_old && a.production_label ? html`${a.production_label} · ${name}` : html`${name}`;
}

/** 도면팀이 최종 도면을 전달한 주문의 도면에 붙이는 꼬리표. 최종 도면이면 몇 번째인지, 아니면 직접 올렸다고 적는다. */
export function erpDrawingFinalBadgeHtml(a: Attachment | null | undefined): Html {
    if (!a || a.is_superseded || !a.drawing_final_total) return NOTHING;
    if (a.drawing_final_rank) {
        const label = a.drawing_final_total > 1 ? `최종 ${a.drawing_final_rank}` : '최종';
        return html`<span class="erp-attachment-final-badge" title="도면팀이 전달한 최종 도면입니다">${label}</span>`;
    }
    return html`<span class="erp-attachment-final-badge erp-attachment-final-badge--manual" title="도면 전달을 거치지 않고 직접 올린 파일입니다">직접 업로드</span>`;
}

/** 사무실이 도면으로 올린 AS 그림에만 붙이는 꼬리표. 사진에는 붙이지 않는다. */
export function erpAsKindBadgeHtml(a: Pick<Attachment, 'category' | 'as_kind'> | null | undefined): Html {
    return a && a.category === 'as' && a.as_kind === 'drawing'
        ? html`<span class="foms-as-kind-tag" title="사무실이 AS 도면으로 올린 그림입니다">도면</span>`
        : NOTHING;
}
