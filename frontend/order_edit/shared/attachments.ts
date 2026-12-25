/** 첨부 목록을 받아 두고 분류와 품목 연결을 맡는다. */
import { erpRenderAttachments } from './attachment-list';
import { erpExpandMobileAttachmentSections } from './item-attachments';
import { erpGetItemRows } from './item-rows';
import { ERP_ORDER_ENABLED, ORDER_ID } from './order-id';
import { escapeHtml } from './words';

// ============================================
// ERP Order: Attachments (photo/video)
// ============================================
export let __erpAttachments = [];
export const ERP_ATTACHMENT_CATEGORY_LABELS = {
    measurement: '실측',
    drawing: '도면',
    construction: '시공',
    as: 'AS',
    production: '생산'  // 생산 도면 펜 기록(설계서 2026-11-28 §5) — 그림이 있을 때만 무리가 생긴다
};

export function erpNormalizeAttachmentCategory(category) {
    const c = String(category || '').trim().toLowerCase();
    if (c === 'drawing' || c === 'construction' || c === 'as' || c === 'production') return c;
    return 'measurement';
}

export function erpAttachmentSupportsItemLink(attachmentOrCategory) {
    const category = typeof attachmentOrCategory === 'object' && attachmentOrCategory
        ? attachmentOrCategory.category
        : attachmentOrCategory;
    const normalized = erpNormalizeAttachmentCategory(category);
    return normalized === 'measurement' || normalized === 'drawing';
}

export function erpAttachmentsSetStatus(text, isError = false) {
    const el = document.getElementById('erp-attachments-status');
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('text-danger', !!isError);
    el.classList.toggle('text-muted', !isError);
}

export function erpParseAttachmentItemIndex(rawValue) {
    if (rawValue === null || rawValue === undefined || rawValue === '') return null;
    const n = Number(rawValue);
    if (!Number.isInteger(n) || n < 0) return null;
    return n;
}

export function erpBuildAttachmentItemOptions(selectedIndex) {
    const rows = erpGetItemRows();
    const selected = erpParseAttachmentItemIndex(selectedIndex);
    const options = [`<option value="" ${selected === null ? 'selected' : ''}>공통(제품 미연결)</option>`];
    rows.forEach((row, idx) => {
        const name = String(row.querySelector('[data-erp="product_name"]')?.value || '').trim();
        const label = name ? `항목 ${idx + 1} - ${name}` : `항목 ${idx + 1}`;
        options.push(`<option value="${idx}" ${selected === idx ? 'selected' : ''}>${escapeHtml(label)}</option>`);
    });
    return options.join('');
}

export function erpGetAttachmentById(attachmentId) {
    const targetId = Number(attachmentId);
    return (__erpAttachments || []).find(x => Number(x.id) === targetId) || null;
}

async function erpPatchAttachmentItemIndex(attachmentId, itemIndex) {
    const body = { item_index: itemIndex === null ? null : Number(itemIndex) };
    const res = await fetch(`/api/orders/${ORDER_ID}/attachments/${attachmentId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!data.success) {
        throw new Error(data.message || '첨부 연결 변경 실패');
    }
    return data.attachment || null;
}

export async function erpLinkAttachmentToItem(attachmentId, itemIndexValue) {
    try {
        const itemIndex = (itemIndexValue === '' || itemIndexValue === null || itemIndexValue === undefined)
            ? null
            : erpParseAttachmentItemIndex(itemIndexValue);
        if (itemIndexValue !== '' && itemIndex === null) {
            throw new Error('유효한 항목을 선택하세요.');
        }
        await erpPatchAttachmentItemIndex(attachmentId, itemIndex);
        erpAttachmentsSetStatus('첨부 연결이 변경되었습니다.');
        await erpLoadAttachments();
    } catch (e) {
        console.error(e);
        erpAttachmentsSetStatus(String(e?.message || e), true);
    }
}

export function erpCountCurrentAttachments(list) {
    return (list || []).filter((a) => !a.is_superseded).length;
}

export async function erpReindexItemLinkedAttachmentsAfterItemRemoval(removedIndex) {
    if (!ORDER_ID || removedIndex < 0) return;
    const list = (__erpAttachments || []).filter((a) => erpAttachmentSupportsItemLink(a));
    const updates = [];
    list.forEach((a) => {
        const idx = erpParseAttachmentItemIndex(a.item_index);
        if (idx === null) return;
        if (idx === removedIndex) updates.push({ id: a.id, itemIndex: null });
        else if (idx > removedIndex) updates.push({ id: a.id, itemIndex: idx - 1 });
    });
    if (!updates.length) return;
    erpAttachmentsSetStatus('항목 삭제로 이미지 연결을 조정 중입니다...');
    for (const u of updates) {
        await erpPatchAttachmentItemIndex(u.id, u.itemIndex);
    }
    await erpLoadAttachments();
}

export async function erpLoadAttachments() {
    if (!ERP_ORDER_ENABLED) return;
    if (!ORDER_ID) return;
    try {
        // 파일 input 초기화 (이전 주문의 파일이 남아있지 않도록)
        const fileInput = document.getElementById('erp-attachments-input');
        if (fileInput) {
            fileInput.value = '';
        }

        // 교체된 옛 도면은 받지 않는다 — 주문 화면은 최종 도면만(2026-09-30 사용자 결정, 주문 5331).
        // 옛 도면 이력은 도면 작업실 타임라인에서 본다. 채널톡 발주방 PUSH·고객 링크도 최종본만.
        const res = await fetch(`/api/orders/${ORDER_ID}/attachments`);
        const data = await res.json();
        if (!data.success) throw new Error(data.message || '첨부 목록 조회 실패');
        const loaded = data.attachments || [];
        if (window.erpAsRounds) window.erpAsRounds.set(data.as_rounds);
        // 옛 도면은 뒤로(원래 순서 유지) — 갤러리·전체화면 넘김 순서가 같게 배열 자체를 정렬한다.
        // 도면팀 최종본은 전달 순번대로 맨 앞에(목록 API drawing_final_rank), 나머지는 서버 순서 그대로.
        const finals = loaded.filter((a) => !a.is_superseded && a.drawing_final_rank)
            .sort((x, y) => x.drawing_final_rank - y.drawing_final_rank);
        const others = loaded.filter((a) => !a.is_superseded && !a.drawing_final_rank);
        __erpAttachments = finals.concat(others, loaded.filter((a) => a.is_superseded));
        erpRenderAttachments();
        erpExpandMobileAttachmentSections();
    } catch (e) {
        console.error(e);
        erpAttachmentsSetStatus(String(e?.message || e), true);
    }
}
