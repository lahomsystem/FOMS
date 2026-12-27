/** 고른 파일을 분류에 맞춰 올리고 첨부를 지운다. */
import { type Html } from '../../shell/html';
import { ask } from '../../shell/hub';
import { addPendingTiles, openUploadBar, sendFiles } from './attachment-pending';
import { type Attachment, erpAttachmentsSetStatus, erpLoadAttachments, erpNormalizeAttachmentCategory } from './attachments';
import { htmlAsWritten } from './html-as-written';
import { ERP_ORDER_ENABLED, ORDER_ID, erpRequireOrderIdOrWarn } from './order-id';

/** AS 사진이 붙을 기록과 그 안의 차례. 다른 분류에서는 비어 있다. */
interface AsPlace {
    asLogId: number | string | null;
    asKind: string;
    sortOrders: number[] | null;
}

type EnsureAsPlace = (orderId: number) => Promise<{ asLogId: number | string; nextSort: number }>;

/** 무엇을 눌러 올리는지에 따라 파일 칸을 고른다. 사진첩 단추에는 사진첩을 여는 칸이 따로 있다. */
function erpResolveCommonAttachmentInput(source?: Element | null): HTMLInputElement | null {
    if (source instanceof HTMLInputElement) return source;
    const fromGallery = source?.getAttribute('data-erp-common-attachment-gallery-trigger') === '1';
    return (fromGallery ? document.querySelector<HTMLInputElement>('#erp-attachments-gallery-input') : null)
        || document.querySelector<HTMLInputElement>('#erp-attachments-input');
}

function erpOpenCommonAttachmentPicker(input: HTMLInputElement): void {
    input.multiple = true;
    input.click();
}

export async function erpUploadSelectedAttachments(source?: Element | null): Promise<void> {
    if (!ERP_ORDER_ENABLED) return;
    const input = erpResolveCommonAttachmentInput(source);
    if (!input) {
        erpAttachmentsSetStatus('업로드할 파일을 선택하세요.', true);
        return;
    }
    if (!input.files?.length) {
        erpOpenCommonAttachmentPicker(input);
        return;
    }
    await erpUploadCommonAttachmentFiles(Array.from(input.files));
    input.value = ''; // 같은 파일을 다시 골라도 올라가게 비운다.
}

/** 이 화면이 아는 도면팀 최종 도면의 장수. */
function erpDrawingFinalCount(): number {
    const finals = window.__erpLastStructuredData?.drawing_current_files;
    return Array.isArray(finals) ? finals.filter((f) => String(f?.key || '').trim()).length : 0;
}

/** 최종 도면이 있는 주문에 도면을 또 올리면 같은 도면이 겹치기 쉬워 먼저 묻는다. */
function erpDrawingFinalConfirmText(count: number): string {
    return `도면팀 최종 도면이 이미 ERP 에 있습니다(${count}장).\n`
        + "고객 컨펌은 '고객컨펌 완료'로 끝나고, 발주 PUSH 에도 자동으로 들어갑니다.\n"
        + "도면을 고쳐야 하면 '수정 요청'을 쓰세요.\n\n"
        + '그래도 올릴까요?';
}

/** AS 사진은 붙을 기록이 있어야 올린다. 못 만들면 까닭을 보여 주고 `null` 을 준다. */
async function prepareAsPlace(orderId: number, categoryEl: Element | null, files: File[]): Promise<AsPlace | null> {
    const asKind = ask<(root: Element | null) => string>('fomsAsKindValue')?.(categoryEl) ?? '';
    const ensure = ask<EnsureAsPlace>('fomsEnsureAsUploadAnchor');
    if (!ensure) {
        erpAttachmentsSetStatus('AS 첨부 위치를 준비하지 못했습니다.', true);
        return null;
    }
    try {
        const { asLogId, nextSort } = await ensure(orderId);
        return { asLogId, asKind, sortOrders: files.map((_file, index) => nextSort + index) };
    } catch (err) {
        erpAttachmentsSetStatus(String((err as Partial<Error> | null)?.message || err || 'AS 첨부 위치를 만들지 못했습니다.'), true);
        return null;
    }
}

const pendingCard = (id: string, name: string, picture: string): Html => htmlAsWritten`
<div id="${id}" class="col-md-4 col-sm-6 col-12 opacity-75">
<div class="card h-100 bg-light border-dashed">
    <div class="card-body p-2 d-flex flex-column align-items-center justify-content-center position-relative">
        <img src="${picture}" class="rounded mb-2" style="width:100%;height:180px;object-fit:cover;filter:grayscale(80%);">
        <div class="spinner-border text-primary position-absolute" style="top:50%;left:50%;margin-top:-1rem;margin-left:-1rem;" role="status"></div>
        <div class="small text-truncate w-100 text-center" title="${name}">${name}</div>
        <div class="small text-primary fw-bold mt-1 opt-pct">0%</div>
    </div>
</div>
</div>`;

/** 파일을 올리고 올라간 장수를 준다. 화면을 열어 둔 사이 최종 도면이 와서 서버가 되돌린 파일은 물어보고 한 번 더 올린다. */
async function sendAll(files: File[], category: string, { asLogId, asKind, sortOrders }: AsPlace, confirmed: boolean): Promise<number> {
    const bar = openUploadBar();
    const send = (some: File[], orders: number[] | null, ackDrawingFinal: boolean) => sendFiles({
        orderId: ORDER_ID,
        files: some,
        folder: `orders/${ORDER_ID}/${category}`,
        category,
        asLogId,
        asKind,
        sortOrders: orders,
        ackDrawingFinal,
    }, files.length, bar);

    const first = await send(files, sortOrders, confirmed);
    let { ok } = first;
    const results = first.results || [];
    const refusedOf = <T>(list: T[]): T[] => list.filter((_one, i) => results[i]?.error === 'DRAWING_FINAL_EXISTS');
    const refused = refusedOf(files);
    if (!confirmed && refused.length) {
        const count = Number(refusedOf(results)[0]?.data?.count) || 1;
        if (window.confirm(erpDrawingFinalConfirmText(count))) {
            const again = await send(refused, sortOrders && refusedOf(sortOrders), true);
            ok += again.ok;
        }
    }
    bar.close();
    return ok;
}

export async function erpUploadCommonAttachmentFiles(
    files: File[],
    { statusVerb = '업로드', doneVerb = '업로드 완료' }: { statusVerb?: string; doneVerb?: string } = {},
): Promise<void> {
    if (!ERP_ORDER_ENABLED) return;
    if (!files.length) {
        erpAttachmentsSetStatus('업로드할 파일을 선택하세요.', true);
        return;
    }
    const orderId = await erpRequireOrderIdOrWarn('첨부 업로드:');
    if (!orderId) return;
    const categoryEl = document.querySelector<HTMLSelectElement>('#erp-attachments-category');
    const category = erpNormalizeAttachmentCategory(categoryEl?.value);
    const place: AsPlace | null = category === 'as'
        ? await prepareAsPlace(orderId, categoryEl, files)
        : { asLogId: null, asKind: '', sortOrders: null };
    if (!place) return;
    const finalCount = category === 'drawing' ? erpDrawingFinalCount() : 0;
    if (finalCount > 0 && !window.confirm(erpDrawingFinalConfirmText(finalCount))) {
        erpAttachmentsSetStatus('도면 업로드를 취소했습니다.');
        return;
    }

    const gallery = document.getElementById('erp-attachments-gallery');
    if (gallery) addPendingTiles(files, { gallery, where: 'afterbegin', idPrefix: 'opt-ul-gen-', gray: '80%', pcTile: pendingCard });
    erpAttachmentsSetStatus(`${statusVerb} 중... (${files.length}개)`);
    const ok = await sendAll(files, category, place, finalCount > 0);
    erpAttachmentsSetStatus(`${doneVerb}: ${ok}/${files.length}`);
    await erpLoadAttachments();
}

export async function erpDeleteAttachment(attachmentId: Attachment['id']): Promise<void> {
    if (!confirm('첨부파일을 삭제할까요?')) return;
    try {
        const res = await fetch(`/api/orders/${ORDER_ID}/attachments/${attachmentId}`, { method: 'DELETE' });
        const data = await res.json() as { success?: boolean; message?: string };
        if (!data.success) throw new Error(data.message || '삭제 실패');
        erpAttachmentsSetStatus('삭제 완료');
        await erpLoadAttachments();
    } catch (e) {
        console.error(e);
        erpAttachmentsSetStatus(String((e as Partial<Error> | null)?.message || e), true);
    }
}
