/** AS 접수 창에 붙일 파일을 고르고 미리 보여 준다. */
import { html, type Html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { erpAttachmentsSetStatus } from './attachments';
import { htmlAsWritten } from './html-as-written';

/** 끌어서 차례를 바꾸는 미리 보기 목록(as-attachment-order.js). */
interface FileOrder {
    getFiles: () => File[];
    setFiles: (files: File[]) => void;
    addFiles: (files: File[]) => void;
    clear: () => void;
}

interface FileOrderScript {
    mount: (box: HTMLElement, options: { onChange: (files: File[]) => void }) => FileOrder;
}

/** 미리 보기 칸. 만든 목록과 사진 주소를 칸에 달아 둔다. 옛 스크립트도 이 이름으로 읽는다. */
interface PreviewBox extends HTMLElement {
    _asOrder?: FileOrder;
    _objectUrls?: string[];
}

const VIDEO_WARN_BYTES = 10 * 1024 * 1024;

export const asReceivePreviewBox = () => document.querySelector<PreviewBox>('#as-receive-preview');
const filesField = () => document.querySelector<HTMLInputElement>('#as-receive-files');

function erpAsReceiveOrderCtl(): FileOrder | null {
    const previewEl = asReceivePreviewBox();
    const script = ask<FileOrderScript>('fomsAsAttachmentOrder');
    if (!previewEl || !script) return null;
    previewEl._asOrder ||= script.mount(previewEl, {
        onChange: function (files) {
            erpSetFileInputFiles(filesField(), files);
            window.__erpAsReceiveClipboardFiles = files.slice(); // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
            ask<{ scheduleSave: () => void }>('fomsAsReceiveDraft')?.scheduleSave();
        },
    });
    return previewEl._asOrder;
}

function erpRemoveAsReceiveFile(idx: number): void {
    const ctl = erpAsReceiveOrderCtl();
    if (ctl) {
        const files = ctl.getFiles();
        files.splice(idx, 1);
        ctl.setFiles(files);
        return;
    }
    const filesEl = filesField();
    if (!filesEl) return;
    const files = Array.from(filesEl.files || []);
    files.splice(idx, 1);
    erpSetFileInputFiles(filesEl, files);
    erpRenderAsReceiveFilePreview(files);
}

function iconThumb(background: string, icon: string): Html {
    return htmlAsWritten`<div class="d-flex align-items-center justify-content-center ${background} rounded as-attach-order-fallback-box">
                <i class="fas ${icon}"></i></div>`;
}

function thumbHtml(file: File, urls: string[]): Html {
    if (file.type.startsWith('video/')) return iconThumb('bg-dark', 'fa-video text-white');
    if (!file.type.startsWith('image/')) return iconThumb('bg-light', 'fa-file text-secondary');
    const url = URL.createObjectURL(file);
    urls.push(url);
    return html`<img src="${url}" class="img-fluid rounded as-attach-order-fallback-img" alt="">`;
}

function fileCard(file: File, idx: number, urls: string[]): HTMLElement {
    const isBigVideo = file.type.startsWith('video/') && file.size > VIDEO_WARN_BYTES;
    const col = document.createElement('div');
    col.className = 'col-6 col-sm-4 col-md-3';
    setHtml(col, htmlAsWritten`<div class="card h-100">
            <div class="card-body p-2">
                ${thumbHtml(file, urls)}
                ${isBigVideo ? html`<div class="small text-warning mt-1">10MB 초과 - 지연 가능</div>` : ''}
                <div class="d-flex justify-content-between align-items-center mt-1">
                    <div class="small text-truncate" title="${file.name}">${file.name}</div>
                    <button type="button" class="btn btn-outline-danger btn-sm py-0 px-1" data-idx="${idx}" title="삭제">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </div></div>`);
    col.querySelector('[data-idx]')?.addEventListener('click', () => erpRemoveAsReceiveFile(idx));
    return col;
}

/** 고른 파일을 보여 준다. 차례를 바꾸는 스크립트가 없는 화면에서는 카드로 늘어놓는다. */
export function erpRenderAsReceiveFilePreview(files: File[]): void {
    const ctl = erpAsReceiveOrderCtl();
    if (ctl) {
        ctl.setFiles(files);
        return;
    }
    const previewEl = asReceivePreviewBox();
    if (!previewEl) return;
    (previewEl._objectUrls || []).forEach((url) => URL.revokeObjectURL(url));
    const urls: string[] = [];
    previewEl._objectUrls = urls;
    previewEl.innerHTML = '';
    files.forEach((file, idx) => previewEl.appendChild(fileCard(file, idx, urls)));
}

function erpSetFileInputFiles(input: HTMLInputElement | null, files: File[]): boolean {
    if (!input || typeof DataTransfer !== 'function') return false;
    const dt = new DataTransfer();
    files.forEach((file) => dt.items.add(file));
    input.files = dt.files;
    return true;
}

/** 붙여 넣은 파일을 이미 고른 파일 뒤에 더한다. */
export function erpAppendAsReceiveFiles(files?: File[] | null): void {
    const ctl = erpAsReceiveOrderCtl();
    if (ctl) {
        ctl.addFiles(files || []);
        return;
    }
    const filesEl = filesField();
    if (!filesEl) {
        erpAttachmentsSetStatus('AS 첨부 입력 영역을 찾지 못했습니다.', true);
        return;
    }
    const mergedFiles = Array.from(filesEl.files || []).concat(files || []);
    if (erpSetFileInputFiles(filesEl, mergedFiles)) {
        window.__erpAsReceiveClipboardFiles = []; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        filesEl.dispatchEvent(new Event('change', { bubbles: true }));
    } else {
        window.__erpAsReceiveClipboardFiles = mergedFiles; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        erpRenderAsReceiveFilePreview(mergedFiles);
    }
}

/** 보낼 파일. 차례를 바꾼 목록, 붙여 넣은 파일, 파일 칸 차례로 찾는다. */
export function asReceiveFilesToSend(filesEl: HTMLInputElement | null): File[] {
    const order = asReceivePreviewBox()?._asOrder;
    if (order) return order.getFiles();
    const pasted = window.__erpAsReceiveClipboardFiles;
    if (Array.isArray(pasted) && pasted.length) return pasted;
    return Array.from(filesEl?.files || []);
}
