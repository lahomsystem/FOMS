/** 첨부 목록을 받아 두고 분류와 품목 연결을 맡는다. */
import { html, type Html } from '../../shell/html';
import { ask } from '../../shell/hub';
import { erpRenderAttachments } from './attachment-list';
import { erpExpandMobileAttachmentSections } from './item-attachments';
import { erpGetItemRows } from './item-rows';
import { ERP_ORDER_ENABLED, ORDER_ID } from './order-id';

/** 첨부 하나. 서버가 주는 칸 가운데 이 화면이 읽는 것만 적는다. */
export interface Attachment {
    id: number | string;
    category?: string | null;
    filename?: string | null;
    /** image · video · file */
    file_type?: string | null;
    thumbnail_view_url?: string | null;
    /** 원본 */
    view_url?: string | null;
    /** 폭 320px 로 줄인 그림. 그림이 아니면 없다. */
    small_url?: string | null;
    download_url?: string | null;
    /** 딸린 품목의 차례(0부터). 없으면 공통 첨부다. */
    item_index?: number | string | null;
    storage_key?: string | null;
    user_id?: number | string | null;
    can_delete?: boolean;
    /** 새 도면으로 교체된 옛 도면이다. */
    is_superseded?: boolean;
    /** 도면팀이 전달한 최종 도면 가운데 몇 번째인지. */
    drawing_final_rank?: number | null;
    drawing_final_total?: number | null;
    /** 도면이 바뀌어 따로 남은 생산 그림이다. */
    production_old?: boolean;
    production_label?: string | null;
    as_kind?: string | null;
}

interface AttachmentAnswer {
    success?: boolean;
    message?: string;
    attachments?: Attachment[] | null;
    /** 읽지 않고 지난 AS 회차 화면에 그대로 넘긴다. */
    as_rounds?: unknown;
}

/** 도면팀이 만든 지난 AS 회차 도면을 보여 주는 화면. */
interface AsRounds {
    set(rounds: unknown): void;
    count(): number;
    sectionHtml(label: string, photos: Attachment[]): string;
}

type ItemIndex = number | string | null | undefined;

export const asRounds = () => ask<AsRounds>('erpAsRounds');

/** 지금 주문의 첨부. 화면에 보이는 차례대로 담는다. */
export let erpAttachments: Attachment[] = [];
export const ERP_ATTACHMENT_CATEGORY_LABELS = {
    measurement: '실측',
    drawing: '도면',
    construction: '시공',
    as: 'AS',
    production: '생산'  // 생산 도면에 펜으로 적은 그림. 그림이 있을 때만 칸이 생긴다.
};

export type AttachmentCategory = keyof typeof ERP_ATTACHMENT_CATEGORY_LABELS;

export function erpNormalizeAttachmentCategory(category: string | null | undefined): AttachmentCategory {
    const c = String(category || '').trim().toLowerCase();
    if (c === 'drawing' || c === 'construction' || c === 'as' || c === 'production') return c;
    return 'measurement';
}

export function erpAttachmentSupportsItemLink(attachmentOrCategory: Attachment | string | null | undefined): boolean {
    const category = typeof attachmentOrCategory === 'object' && attachmentOrCategory
        ? attachmentOrCategory.category
        : attachmentOrCategory;
    const normalized = erpNormalizeAttachmentCategory(category);
    return normalized === 'measurement' || normalized === 'drawing';
}

export function erpAttachmentsSetStatus(text: string, isError = false): void {
    const el = document.getElementById('erp-attachments-status');
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('text-danger', !!isError);
    el.classList.toggle('text-muted', !isError);
}

export function erpParseAttachmentItemIndex(rawValue: ItemIndex): number | null {
    if (rawValue === null || rawValue === undefined || rawValue === '') return null;
    const n = Number(rawValue);
    if (!Number.isInteger(n) || n < 0) return null;
    return n;
}

export function erpBuildAttachmentItemOptions(selectedIndex: ItemIndex): Html {
    const rows = erpGetItemRows();
    const selected = erpParseAttachmentItemIndex(selectedIndex);
    const options = [html`<option value="" ${selected === null ? 'selected' : ''}>공통(제품 미연결)</option>`];
    rows.forEach((row, idx) => {
        const name = String(row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value || '').trim();
        const label = name ? `항목 ${idx + 1} - ${name}` : `항목 ${idx + 1}`;
        options.push(html`<option value="${idx}" ${selected === idx ? 'selected' : ''}>${label}</option>`);
    });
    return html`${options}`;
}

export function erpGetAttachmentById(attachmentId: number | string): Attachment | null {
    const targetId = Number(attachmentId);
    return (erpAttachments || []).find(x => Number(x.id) === targetId) || null;
}

async function erpPatchAttachmentItemIndex(attachmentId: number | string, itemIndex: number | null): Promise<void> {
    const body = { item_index: itemIndex === null ? null : Number(itemIndex) };
    const res = await fetch(`/api/orders/${ORDER_ID}/attachments/${attachmentId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
    });
    const data: AttachmentAnswer = await res.json();
    if (!data.success) {
        throw new Error(data.message || '첨부 연결 변경 실패');
    }
}

export async function erpLinkAttachmentToItem(attachmentId: number | string, itemIndexValue: ItemIndex): Promise<void> {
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
        erpAttachmentsSetStatus(String((e as Partial<Error> | null)?.message || e), true);
    }
}

export function erpCountCurrentAttachments(list: Attachment[]): number {
    return (list || []).filter((a) => !a.is_superseded).length;
}

export async function erpReindexItemLinkedAttachmentsAfterItemRemoval(removedIndex: number): Promise<void> {
    if (!ORDER_ID || removedIndex < 0) return;
    const list = (erpAttachments || []).filter((a) => erpAttachmentSupportsItemLink(a));
    const updates: { id: number | string; itemIndex: number | null }[] = [];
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

export async function erpLoadAttachments(): Promise<void> {
    if (!ERP_ORDER_ENABLED) return;
    if (!ORDER_ID) return;
    try {
        // 앞 주문에서 고른 파일이 남지 않게 비운다.
        const fileInput = document.querySelector<HTMLInputElement>('#erp-attachments-input');
        if (fileInput) {
            fileInput.value = '';
        }

        // 교체된 옛 도면은 받지 않는다. 주문 화면에는 최종 도면만 보이고, 옛 도면은 도면 작업실에서 본다.
        const res = await fetch(`/api/orders/${ORDER_ID}/attachments`);
        const data: AttachmentAnswer = await res.json();
        if (!data.success) throw new Error(data.message || '첨부 목록 조회 실패');
        const loaded = data.attachments || [];
        asRounds()?.set(data.as_rounds);
        // 도면팀 최종 도면은 전달한 차례대로 맨 앞에, 교체된 옛 도면은 맨 뒤에 둔다. 나머지는 서버가 준 차례 그대로다.
        // 목록에서 보이는 차례와 크게 보며 넘기는 차례가 같도록 목록 자체를 바꿔 둔다.
        const finals = loaded.filter((a) => !a.is_superseded && a.drawing_final_rank)
            .sort((x, y) => Number(x.drawing_final_rank) - Number(y.drawing_final_rank));
        const others = loaded.filter((a) => !a.is_superseded && !a.drawing_final_rank);
        erpAttachments = finals.concat(others, loaded.filter((a) => a.is_superseded));
        erpRenderAttachments();
        erpExpandMobileAttachmentSections();
    } catch (e) {
        console.error(e);
        erpAttachmentsSetStatus(String((e as Partial<Error> | null)?.message || e), true);
    }
}
