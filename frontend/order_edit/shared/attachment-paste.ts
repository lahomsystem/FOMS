/** 복사한 그림을 붙여 넣어 올린다. */
import { erpAppendAsReceiveFiles } from './as-receive-files';
import { erpUploadCommonAttachmentFiles } from './attachment-upload';
import { erpAttachmentsSetStatus } from './attachments';
import { erpUploadItemAttachments } from './item-attachments';

/** 듣기를 한 번만 걸려고 남기는 표시. 화면이 새로 그려지면 표시도 새로 시작한다. */
interface PasteRoot extends HTMLElement {
    _erpPasteUploadBound?: boolean;
    _erpAsReceivePasteBound?: boolean;
}

const EXTENSIONS: Record<string, string> = { 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif' };

/** 화면에서 바로 복사한 그림은 이름이 없거나 모두 같아서 붙인 시각으로 이름을 짓는다. */
function erpBuildClipboardImageFilename(type: string, index: number): string {
    const now = new Date();
    const pad = (n: number): string => String(n).padStart(2, '0');
    const day = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`;
    const time = `${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
    const suffix = index > 0 ? `-${index + 1}` : '';
    return `capture-${day}-${time}${suffix}.${EXTENSIONS[type.toLowerCase()] || 'png'}`;
}

function erpGetClipboardImageFiles(event: ClipboardEvent): File[] {
    const files: File[] = [];
    for (const item of Array.from(event.clipboardData?.items ?? [])) {
        if (item.kind !== 'file' || !item.type.startsWith('image/')) continue;
        const raw = item.getAsFile();
        if (!raw) continue;
        const type = raw.type || item.type;
        files.push(new File([raw], erpBuildClipboardImageFilename(type, files.length), { type, lastModified: Date.now() }));
    }
    return files;
}

function erpFindAttachmentPasteZone(target: EventTarget | null): HTMLElement | null {
    return target instanceof Element ? target.closest<HTMLElement>('[data-erp-attachment-paste-zone]') : null;
}

/** 지금 붙여 넣으면 들어갈 자리를 파랗게 두른다. */
function erpSetAttachmentPasteZoneActive(zone: HTMLElement, isActive: boolean): void {
    zone.classList.toggle('border-primary', isActive);
    zone.classList.toggle('shadow-sm', isActive);
    zone.style.borderColor = isActive ? '#0d6efd' : '';
    zone.style.boxShadow = isActive ? '0 0 0 0.2rem rgba(13,110,253,0.18)' : '';
    zone.style.backgroundColor = isActive ? '#eef6ff' : '';
}

async function pasteToItem(zone: HTMLElement, files: File[]): Promise<void> {
    const row = zone.closest('.erp-item-row');
    const itemIndex = row ? Array.from(document.querySelectorAll('.erp-item-row')).indexOf(row) : -1;
    if (itemIndex < 0) {
        erpAttachmentsSetStatus('붙여넣을 제품 항목을 찾지 못했습니다.', true);
        return;
    }
    await erpUploadItemAttachments(itemIndex, files);
}

async function erpHandleAttachmentPaste(event: ClipboardEvent): Promise<void> {
    const zone = erpFindAttachmentPasteZone(event.target) || erpFindAttachmentPasteZone(document.activeElement);
    if (!zone) return;
    const files = erpGetClipboardImageFiles(event);
    if (!files.length) return;
    event.preventDefault();
    const place = zone.getAttribute('data-erp-attachment-paste-zone');
    if (place === 'item') {
        await pasteToItem(zone, files);
    } else if (place === 'as-receive') {
        erpAppendAsReceiveFiles(files);
    } else {
        await erpUploadCommonAttachmentFiles(files, {
            statusVerb: '붙여넣은 이미지 업로드',
            doneVerb: '붙여넣은 이미지 업로드 완료',
        });
    }
}

/** 글을 적는 칸에 커서가 있으면 글 붙여넣기로 둔다. */
function isTyping(): boolean {
    const active = document.activeElement;
    return active instanceof HTMLTextAreaElement || (active instanceof HTMLInputElement && active.type !== 'file');
}

/**
 * AS 접수 창에서 그림을 붙여 넣게 한다. 창은 주문서 밖에 있어 따로 건다.
 * 커서가 창 안에 있어야 붙여넣기를 들을 수 있으므로, 창이 뜨거나 빈 곳을 누르면 커서를 붙이는 자리로 옮긴다.
 */
function erpBindAsReceiveModalPaste(): void {
    const modal = document.querySelector<PasteRoot>('#asReceiveModal');
    if (!modal || modal._erpAsReceivePasteBound) return;
    modal._erpAsReceivePasteBound = true;
    const zone = modal.querySelector<HTMLElement>('[data-erp-attachment-paste-zone="as-receive"]');
    if (!zone) return;

    const focusZone = (): void => {
        if (modal.classList.contains('show')) zone.focus({ preventScroll: true });
    };
    modal.addEventListener('shown.bs.modal', focusZone);
    modal.addEventListener('click', ({ target }) => {
        if ((target as Element).closest('textarea,input,button,a,select,[data-bs-dismiss],[role="button"]')) return;
        focusZone();
    });
    const fileInput = modal.querySelector('#as-receive-files');
    fileInput?.addEventListener('mousedown', (e) => e.preventDefault());
    fileInput?.addEventListener('click', () => setTimeout(focusZone, 250)); // 파일 고르는 창이 커서를 가져간 뒤에 되찾는다.

    modal.addEventListener('paste', (event) => {
        if (isTyping()) return;
        const files = erpGetClipboardImageFiles(event);
        if (!files.length) return;
        event.preventDefault();
        event.stopPropagation();
        erpAppendAsReceiveFiles(files);
        erpSetAttachmentPasteZoneActive(zone, true);
        setTimeout(() => erpSetAttachmentPasteZoneActive(zone, false), 800);
    });
    zone.addEventListener('focus', () => erpSetAttachmentPasteZoneActive(zone, true));
    zone.addEventListener('blur', () => erpSetAttachmentPasteZoneActive(zone, false));
}

/** 주문서와 AS 접수 창에서 붙여넣기를 듣는다. 화면이 다시 붙어도 같은 요소에는 한 번만 건다. */
export function erpBindAttachmentPasteUpload(): void {
    const root = document.querySelector<PasteRoot>('#erp-order');
    if (!root || root._erpPasteUploadBound) return;
    root._erpPasteUploadBound = true;
    root.addEventListener('paste', erpHandleAttachmentPaste);
    root.addEventListener('click', ({ target }) => {
        const zone = erpFindAttachmentPasteZone(target);
        if (!zone || (target as Element).closest('button,a,input,select,textarea')) return;
        zone.focus({ preventScroll: true });
    });
    const mark = (isActive: boolean) => ({ target }: FocusEvent): void => {
        const zone = erpFindAttachmentPasteZone(target);
        if (zone) erpSetAttachmentPasteZoneActive(zone, isActive);
    };
    root.addEventListener('focusin', mark(true));
    root.addEventListener('focusout', mark(false));
    erpBindAsReceiveModalPaste();
}
