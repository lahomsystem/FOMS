/** AS 접수 창에 붙일 파일을 고르고 미리 보여 준다. */
import { erpAttachmentsSetStatus } from './attachments';
import { escapeHtml } from './words';

function erpAsReceiveOrderCtl() {
    const previewEl = document.getElementById('as-receive-preview');
    if (!previewEl || !window.fomsAsAttachmentOrder) return null;
    if (!previewEl._asOrder) {
        previewEl._asOrder = window.fomsAsAttachmentOrder.mount(previewEl, {
            onChange: function (files) {
                const filesEl = document.getElementById('as-receive-files');
                erpSetFileInputFiles(filesEl, files);
                window.__erpAsReceiveClipboardFiles = files.slice();
                if (window.fomsAsReceiveDraft) window.fomsAsReceiveDraft.scheduleSave();
            }
        });
    }
    return previewEl._asOrder;
}

function erpRemoveAsReceiveFile(idx) {
    const ctl = erpAsReceiveOrderCtl();
    if (ctl) {
        const files = ctl.getFiles();
        files.splice(idx, 1);
        ctl.setFiles(files);
        return;
    }
    const filesEl = document.getElementById('as-receive-files');
    if (!filesEl) return;
    const files = Array.from(filesEl.files || []);
    files.splice(idx, 1);
    erpSetFileInputFiles(filesEl, files);
    erpRenderAsReceiveFilePreview(files);
}

export function erpRenderAsReceiveFilePreview(files) {
    const ctl = erpAsReceiveOrderCtl();
    if (ctl) {
        ctl.setFiles(Array.isArray(files) ? files : []);
        return;
    }
    const previewEl = document.getElementById('as-receive-preview');
    if (!previewEl) return;
    const AS_VIDEO_SIZE_WARN = 10 * 1024 * 1024;
    (previewEl._objectUrls || []).forEach(function (u) { try { URL.revokeObjectURL(u); } catch (_) {} });
    previewEl._objectUrls = [];
    previewEl.innerHTML = '';
    (Array.isArray(files) ? files : []).forEach(function (f, idx) {
        const isImage = (f.type || '').startsWith('image/');
        const isVideo = (f.type || '').startsWith('video/');
        const isSizeWarn = isVideo && f.size > AS_VIDEO_SIZE_WARN;
        let thumbHtml = '';
        if (isImage) {
            const objUrl = URL.createObjectURL(f);
            previewEl._objectUrls.push(objUrl);
            thumbHtml = `<img src="${objUrl}" class="img-fluid rounded as-attach-order-fallback-img" alt="">`;
        } else if (isVideo) {
            thumbHtml = `<div class="d-flex align-items-center justify-content-center bg-dark rounded as-attach-order-fallback-box">
                <i class="fas fa-video text-white"></i></div>`;
        } else {
            thumbHtml = `<div class="d-flex align-items-center justify-content-center bg-light rounded as-attach-order-fallback-box">
                <i class="fas fa-file text-secondary"></i></div>`;
        }
        const col = document.createElement('div');
        col.className = 'col-6 col-sm-4 col-md-3';
        col.innerHTML = `<div class="card h-100">
            <div class="card-body p-2">
                ${thumbHtml}
                ${isSizeWarn ? '<div class="small text-warning mt-1">10MB 초과 - 지연 가능</div>' : ''}
                <div class="d-flex justify-content-between align-items-center mt-1">
                    <div class="small text-truncate" title="${escapeHtml(f.name)}">${escapeHtml(f.name)}</div>
                    <button type="button" class="btn btn-outline-danger btn-sm py-0 px-1" data-idx="${idx}" title="삭제">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </div></div>`;
        col.querySelector('[data-idx]').addEventListener('click', function () {
            erpRemoveAsReceiveFile(parseInt(this.getAttribute('data-idx'), 10));
        });
        previewEl.appendChild(col);
    });
}

function erpSetFileInputFiles(input, files) {
    if (!input || typeof DataTransfer !== 'function') return false;
    const dt = new DataTransfer();
    (Array.isArray(files) ? files : []).forEach(function (file) {
        dt.items.add(file);
    });
    input.files = dt.files;
    return true;
}

export function erpAppendAsReceiveFiles(files) {
    const ctl = erpAsReceiveOrderCtl();
    if (ctl) {
        ctl.addFiles(files || []);
        return;
    }
    const filesEl = document.getElementById('as-receive-files');
    if (!filesEl) {
        erpAttachmentsSetStatus('AS 첨부 입력 영역을 찾지 못했습니다.', true);
        return;
    }
    const mergedFiles = Array.from(filesEl.files || []).concat(files || []);
    if (erpSetFileInputFiles(filesEl, mergedFiles)) {
        window.__erpAsReceiveClipboardFiles = [];
        filesEl.dispatchEvent(new Event('change', { bubbles: true }));
    } else {
        window.__erpAsReceiveClipboardFiles = mergedFiles;
        erpRenderAsReceiveFilePreview(mergedFiles);
    }
}
