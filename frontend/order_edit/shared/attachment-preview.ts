/** 첨부를 크게 보여 준다. */
import { html, type Html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { erpSyncAttachmentPreviewActions } from './attachment-rights';
import { erpSupersededBadgeHtml } from './attachment-tile';
import { type Attachment, erpAttachments, erpNormalizeAttachmentCategory } from './attachments';
import { htmlAsWritten } from './html-as-written';

/** 미리보기 창. 띄우기 전에 커서가 있던 요소를 창에 적어 두고 닫을 때 돌려준다. */
interface PreviewModal extends HTMLElement {
    _fomsPreviewReturnFocus?: HTMLElement | null;
}

interface FullscreenPhotos {
    files: { view_url: string; download_url: string; filename: string; key: string | null }[];
    index: number;
}

type BindModalReset = (modal: HTMLElement, bodyId: string, hooks: {
    saveFocusOnShow: boolean;
    releaseFocusOnHide: () => void;
    restoreFocusOnHidden: () => void;
}) => void;

type BindImageZoom = (body: HTMLElement, options: {
    ensureModalReset: () => void;
    fullscreen: () => FullscreenPhotos | null;
}) => void;

/** 가려진 창 안에 커서가 남으면 브라우저가 경고하므로 닫기 전에 뺀다. */
function erpReleaseAttachmentPreviewModalFocus(modalEl: PreviewModal): void {
    const active = document.activeElement;
    if (active instanceof HTMLElement && modalEl.contains(active)) active.blur();
}

function erpRestoreAttachmentPreviewModalFocus(modalEl: PreviewModal): void {
    const target = modalEl._fomsPreviewReturnFocus;
    modalEl._fomsPreviewReturnFocus = null;
    if (!target || typeof target.focus !== 'function' || !document.contains(target) || modalEl.contains(target)) return;
    target.focus({ preventScroll: true });
}

/** 창을 닫을 때 확대한 크기와 커서를 되돌리게 한다. 여러 번 불러도 창 하나에는 한 번만 걸린다. */
export function erpEnsureAttachmentPreviewModalZoomReset(): void {
    const modalEl = document.querySelector<PreviewModal>('#erpAttachmentPreviewModal');
    if (!modalEl) return;
    ask<BindModalReset>('fomsBindAttachmentPreviewModalZoomReset')?.(modalEl, 'erp-attachment-preview-body', {
        saveFocusOnShow: true,
        releaseFocusOnHide: () => erpReleaseAttachmentPreviewModalFocus(modalEl),
        restoreFocusOnHidden: () => erpRestoreAttachmentPreviewModalFocus(modalEl),
    });
}

function erpBindAttachmentPreviewImageZoom(body: HTMLElement, attachmentId: Attachment['id']): void {
    ask<BindImageZoom>('fomsBindAttachmentPreviewImageZoom')?.(body, {
        ensureModalReset: erpEnsureAttachmentPreviewModalZoomReset,
        // 창을 띄운 뒤에 첨부가 지워질 수 있어 누를 때의 목록으로 연다.
        fullscreen: () => erpBuildAttachmentFullscreenPayload(attachmentId),
    });
}

/** 저장소가 바로 내준 주소는 시간이 지나면 끊긴다. */
function isSignedStorageUrl(url: string | null | undefined): boolean {
    return /(?:^|\/\/|[.])r2\.cloudflarestorage\.com/i.test(url || '') ||
        /(?:[?&](?:X-Amz-Signature|Signature)=)/i.test(url || '');
}

/** 창을 오래 띄워 두어도 끊기지 않게 우리 서버의 파일 주소로 바꾼다. */
function erpStableAttachmentUrls(a: Attachment) {
    const storageKey = a.storage_key || a.download_url?.replace(/^\/api\/files\/download\//, '') || null;
    const path = storageKey?.split('/').map(encodeURIComponent).join('/');
    const stable = (kind: 'view' | 'download'): string => (path ? `/api/files/${kind}/${path}` : '#');
    return {
        storageKey,
        viewUrl: !a.view_url || isSignedStorageUrl(a.view_url) ? stable('view') : a.view_url,
        downloadUrl: !a.download_url || isSignedStorageUrl(a.download_url) ? stable('download') : a.download_url,
    };
}

/** 첨부 목록이 그림으로 보여 주는 것과 같은 잣대다. 다르면 문서가 사진 사이에 낀다. */
function erpAttachmentIsImage(a: Attachment): boolean {
    return String(a.file_type || '').toLowerCase() === 'image';
}

/** 첨부 목록이 분류를 늘어놓는 차례. 화살표로 넘기는 차례도 이것을 따른다. */
const CATEGORY_ORDER = ['measurement', 'drawing', 'construction', 'as', 'production'];

/**
 * 전체 화면에서 화살표로 넘겨 볼 사진들. 누른 것이 사진이 아니면 없다.
 * 전체 화면에는 '교체됨' 표시가 없으므로 지금 도면과 교체된 옛 도면을 섞지 않는다.
 */
function erpBuildAttachmentFullscreenPayload(attachmentId: Attachment['id']): FullscreenPhotos | null {
    const isClicked = (a: Attachment): boolean => Number(a.id) === Number(attachmentId);
    const superseded = !!erpAttachments.find(isClicked)?.is_superseded;
    const rank = (a: Attachment): number => CATEGORY_ORDER.indexOf(erpNormalizeAttachmentCategory(a.category));
    const photos = erpAttachments
        .filter((a) => erpAttachmentIsImage(a) && !!a.is_superseded === superseded)
        .sort((x, y) => rank(x) - rank(y));
    const index = photos.findIndex(isClicked);
    if (index < 0) return null;
    const files = photos.map((a) => {
        const urls = erpStableAttachmentUrls(a);
        return {
            view_url: urls.viewUrl,
            download_url: urls.downloadUrl,
            filename: a.filename || '이미지',
            key: urls.storageKey,
        };
    });
    return { files, index };
}

/** 창 안에 넣을 화면. 동영상은 틀고, 문서는 내려받게 하고, 나머지는 그림으로 보여 준다. */
function previewHtml(a: Attachment, viewUrl: string, downloadUrl: string): Html {
    const caption = html`<div class="small text-muted mt-2 erp-attachment-preview-caption">${erpSupersededBadgeHtml(a)}${a.filename || ''}</div>`;
    if (a.file_type === 'video') {
        return htmlAsWritten`
<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
<video src="${viewUrl}" controls autoplay style="width:100%;height:100%;"></video>
</div>
${caption}
`;
    }
    if (a.file_type === 'file') {
        return htmlAsWritten`
<div class="d-flex flex-column align-items-center justify-content-center text-center p-4" style="min-height: 280px;">
<i class="fas fa-file-alt text-secondary mb-3" style="font-size: 3rem;"></i>
<div class="fw-semibold mb-2">${erpSupersededBadgeHtml(a)}${a.filename || '파일'}</div>
<div class="small text-muted mb-3">문서 파일은 미리보기를 지원하지 않습니다.</div>
<a class="btn btn-primary" href="${downloadUrl}" target="_blank" rel="noopener">
    <i class="fas fa-download"></i> 다운로드
</a>
</div>
`;
    }
    return htmlAsWritten`
<img src="${viewUrl}" alt="${a.filename || ''}" class="img-fluid rounded erp-attachment-preview-img" draggable="false">
${caption}
`;
}

export function erpOpenAttachmentPreview(attachmentId: Attachment['id']): void {
    const a = erpAttachments.find((one) => Number(one.id) === Number(attachmentId));
    if (!a) return;
    const modalEl = document.getElementById('erpAttachmentPreviewModal');
    const body = document.getElementById('erp-attachment-preview-body');
    const download = document.querySelector<HTMLAnchorElement>('#erp-attachment-preview-download');
    if (!modalEl || !body || !download) return;

    const { viewUrl, downloadUrl } = erpStableAttachmentUrls(a);
    download.href = downloadUrl;
    erpSyncAttachmentPreviewActions(a);
    setHtml(body, previewHtml(a, viewUrl, downloadUrl));
    if (a.file_type !== 'video' && a.file_type !== 'file') erpBindAttachmentPreviewImageZoom(body, a.id);
    erpEnsureAttachmentPreviewModalZoomReset();
    // 창을 띄우는 bootstrap 은 모든 화면이 먼저 싣는다.
    window.bootstrap!.Modal!.getOrCreateInstance!(modalEl).show();
}
