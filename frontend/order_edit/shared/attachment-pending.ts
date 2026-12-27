/** 첨부를 올리는 동안 임시 칸과 진행 막대를 보여 준다. */
import { html, type Html } from '../../shell/html';
import { ask } from '../../shell/hub';
import { erpIsMobileAttachmentLayout } from './attachment-tile';
import { erpAttachmentsSetStatus } from './attachments';
import { htmlAsWritten } from './html-as-written';

/** 올리는 파일. `pendingId` 는 그 파일의 임시 칸이다. */
type PendingFile = File & { pendingId?: string };

interface Place {
    gallery: Element;
    where: 'afterbegin' | 'beforeend';
    idPrefix: string;
    /** 폰의 임시 칸 그림을 얼마나 흑백으로 보일지. */
    gray: string;
    pcTile: (id: string, name: string, picture: string) => Html;
}

interface UploadRequest {
    orderId: number;
    files: File[];
    folder: string;
    category: string;
    itemIndex?: number;
    asLogId?: number | string | null;
    asKind?: string;
    /** 보이는 차례. `files` 와 길이가 같다. */
    sortOrders?: number[] | null;
    /** 최종 도면이 이미 있는데도 올리겠다고 확인했다. */
    ackDrawingFinal?: boolean;
}

interface FileAnswer {
    success?: boolean;
    error?: string;
    data?: { count?: number | string } | null;
}

interface UploadScript {
    (request: UploadRequest & {
        useDirectUpload: boolean;
        onPrepareProgress: (info: { done: number; total: number }) => void;
        onUploadProgress: (info: { done: number }) => void;
        onFileDone: (info: { entry: { originalFile: PendingFile }; result?: FileAnswer | null }) => void;
    }): Promise<{ ok: number; results?: (FileAnswer | null)[] }>;
}

function pictureOf(file: File): string {
    try {
        return URL.createObjectURL(file);
    } catch {
        return ''; // 그림을 못 보여 줘도 올리기는 이어 간다.
    }
}

function mobileTile(id: string, name: string, picture: string, isVideo: boolean, gray: string): Html {
    return htmlAsWritten`
<div id="${id}" class="erp-attachment-tile erp-attachment-tile--pending opacity-75">
    <div class="erp-attachment-tile__media ${isVideo ? 'erp-attachment-tile__media--video' : ''}">
        ${isVideo
        ? html`<i class="fas fa-video"></i><span class="erp-attachment-tile__type"><i class="fas fa-spinner fa-spin"></i></span>`
        : html`<img src="${picture}" alt="${name}" style="filter:grayscale(${gray});">`}
    </div>
    <span class="erp-attachment-tile__name">${name}</span>
    <span class="erp-attachment-tile__badge opt-pct">0%</span>
</div>`;
}

/** 다 올라가기 전에 파일마다 흐린 칸을 먼저 넣는다. */
export function addPendingTiles(files: PendingFile[], { gallery, where, idPrefix, gray, pcTile }: Place): void {
    files.forEach((file, i) => {
        const id = idPrefix + Date.now() + '-' + i;
        file.pendingId = id;
        const { name } = file;
        const picture = pictureOf(file);
        const isVideo = String(file.type || '').startsWith('video/');
        const made = erpIsMobileAttachmentLayout()
            ? mobileTile(id, name, picture, isVideo, gray)
            : pcTile(id, name, picture);
        gallery.insertAdjacentHTML(where, made.text);
    });
}

/** 진행 막대를 보인다. 올리는 사이 화면이 바뀌어도 처음에 잡은 막대만 움직인다. */
export function openUploadBar() {
    const wrap = document.getElementById('erp-attachments-progress');
    const bar = document.getElementById('erp-attachments-progress-bar');
    const fill = (percent: number): void => {
        if (!bar) return;
        bar.style.width = percent + '%';
        bar.textContent = percent + '%';
    };
    if (wrap) wrap.classList.remove('d-none');
    return {
        fill,
        close(): void {
            if (wrap) wrap.classList.add('d-none');
            fill(0);
        },
    };
}

/** 파일을 올리며 진행 막대와 임시 칸의 글을 바꾼다. `total` 은 막대가 다 찼다고 볼 장수다. */
export function sendFiles(request: UploadRequest, total: number, bar: ReturnType<typeof openUploadBar>) {
    // 주문서를 여는 화면은 올리는 스크립트(upload-progress.js)를 늘 함께 싣는다.
    const upload = ask<UploadScript>('fomsUploadOrderAttachmentsBatch')!;
    return upload({
        ...request,
        useDirectUpload: window.USE_DIRECT_UPLOAD || false,
        onPrepareProgress: (info) => {
            erpAttachmentsSetStatus(`이미지 최적화 중... (${info.done}/${info.total})`);
        },
        onUploadProgress: (info) => bar.fill(Math.round((info.done / total) * 100)),
        onFileDone: ({ entry, result }) => {
            const percent = document.getElementById(entry.originalFile.pendingId || '')?.querySelector('.opt-pct');
            if (percent) percent.textContent = result && result.success ? '완료' : '실패';
        },
    });
}
