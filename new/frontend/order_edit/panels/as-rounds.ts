/** 지난 AS 회차를 보여 준다. */
import { html, type Html, NOTHING, setHtml } from '../../shell/html';
import { erpEnsureAttachmentPreviewModalZoomReset } from '../shared/attachment-preview';
import {
  erpCanDeleteAttachment,
  erpSyncAttachmentPreviewActions,
} from '../shared/attachment-rights';
import { erpAsKindBadgeHtml } from '../shared/attachment-tile';
import type { Attachment } from '../shared/attachments';
import { ask, offer } from '../../shell/hub';
import { htmlAsWritten } from '../shared/html-as-written';

interface RoundFile {
    name: string;
    filename?: string;
    thumbnail_url?: string;
    view_url: string;
    download_url: string;
    key?: string;
    is_image?: boolean;
    is_pdf?: boolean;
}

/** 접수와 방문 때 올린 사진. */
type Photo = Attachment & { mid_url?: string };

/** 도면팀이 한 번 보낸 AS 도면 묶음. */
interface Round {
    no: number;
    sent_label?: string;
    files: RoundFile[];
}

type BindImageZoom = (body: HTMLElement, options: {
    ensureModalReset: () => void;
    fullscreen: () => ReturnType<typeof fullscreenPayload>;
}) => void;

declare global {
    interface Window {
        /** 따로 싣는 옛 스크립트가 AS 사진 칸을 그릴 때 찾는다. */
        erpAsRounds?: unknown;
    }
}

let rounds: Round[] = [];
let files: RoundFile[] = []; // 화면 순서 그대로 편 목록 — 단추의 data-as-round-file 이 이 순번이다.

function set(list: unknown): void {
    rounds = Array.isArray(list) ? (list as (Round | null)[]).filter((r): r is Round => !!(r && Array.isArray(r.files) && r.files.length)) : [];
    files = rounds.reduce<RoundFile[]>((all, r) => all.concat(r.files), []);
}

function filePic(f: RoundFile, idx: number): Html {
    if (f.is_image) {
        return htmlAsWritten`<button type="button" class="foms-as-img__pic" data-as-round-file="${idx}" aria-label="${f.name} 크게 보기">
<img src="${f.thumbnail_url || f.view_url}" alt="${f.name}" loading="lazy" decoding="async"></button>`;
    }
    const kind = f.is_pdf ? 'PDF' : '파일';
    return html`<button type="button" class="foms-as-img__pic foms-as-img__pic--pdf" data-as-round-file="${idx}" aria-label="${f.name} 보기">${kind}</button>`;
}

function roundsHtml(): Html {
    let idx = -1;
    return html`${rounds.map((r) => {
        const cards = r.files.map((f) => {
            idx += 1;
            return htmlAsWritten`
<div class="foms-as-img__card">
<span class="foms-as-img__badge">AS 도면</span>
${filePic(f, idx)}
<div class="foms-as-img__row"><span class="foms-as-img__name" title="${f.filename}">${f.name}</span>
<button type="button" class="foms-as-img__btn" data-as-round-file="${idx}">보기</button></div>
</div>`;
        });
        return htmlAsWritten`<div class="foms-as-img__sub">도면팀 AS 도면 · ${r.no}차 <small>${r.sent_label}</small></div>
<div class="foms-as-img__grid">${cards}</div>`;
    })}`;
}

function photoPic(a: Photo): Html {
    const open = html`onclick="erpOpenAttachmentPreview('${a.id}')"`;
    const name = a.filename;
    if (a.file_type === 'image') {
        return htmlAsWritten`<button type="button" class="foms-as-img__pic" ${open} aria-label="${name} 크게 보기">
<img src="${a.mid_url || a.thumbnail_view_url || a.view_url}" alt="${name}" loading="lazy" decoding="async"></button>`;
    }
    if (a.file_type === 'video') {
        return html`<div class="foms-as-img__pic"><video src="${a.view_url}" controls preload="metadata"></video></div>`;
    }
    return html`<button type="button" class="foms-as-img__pic foms-as-img__pic--file" ${open} aria-label="${name} 보기">파일</button>`;
}

function photosHtml(photos: Photo[]): Html {
    if (!photos.length) return NOTHING;
    const cards = photos.map((a) => htmlAsWritten`
<div class="foms-as-img__card">
${erpAsKindBadgeHtml(a)}
${photoPic(a)}
<div class="foms-as-img__row"><span class="foms-as-img__name" title="${a.filename}">${a.filename}</span>
<span class="foms-as-img__btns"><button type="button" class="foms-as-img__btn" onclick="erpOpenAttachmentPreview('${a.id}')">보기</button>
<a class="foms-as-img__btn" href="${a.download_url || '#'}" title="다운로드" aria-label="${a.filename} 다운로드" target="_blank" rel="noopener"><i class="fas fa-download"></i></a>
${erpCanDeleteAttachment(a) ? html`<button type="button" class="foms-as-img__btn" onclick="erpDeleteAttachment('${a.id}')">삭제</button>` : ''}</span></div>
</div>`);
    return html`<div class="foms-as-img__sub">AS 사진</div><div class="foms-as-img__grid">${cards}</div>`;
}

/** AS 무리 전체(머리 줄 + 차수별 도면 + AS 사진). 숫자는 도면과 사진을 합한 수다. 받는 쪽이 여럿이라 글로 준다. */
function sectionHtml(label: string, photos: Photo[]): string {
    return htmlAsWritten`
<div class="col-12 foms-as-img">
<div class="d-flex justify-content-between align-items-center mb-1 mt-2">
    <div class="fw-semibold">${label}</div>
    <span class="badge bg-primary">${files.length + photos.length}</span>
</div>
${roundsHtml()}${photosHtml(photos)}
</div>`.text;
}

/** 넘기기 목록은 AS 도면 그림끼리만 — 첨부 사진과 섞지 않는다. */
function fullscreenPayload(file: RoundFile) {
    const images = files.filter((f) => f.is_image);
    const index = images.indexOf(file);
    if (index < 0) return null;
    return {
        files: images.map((f) => ({
            view_url: f.view_url, download_url: f.download_url, filename: f.filename, key: f.key
        })),
        index: index
    };
}

function open(file: RoundFile): void {
    if (!file.is_image) {
        // PDF 는 브라우저가 바로 보여 준다. 확대 창은 그림 전용이라 새 창으로 연다.
        window.open(file.view_url, '_blank', 'noopener');
        return;
    }
    const modalEl = document.getElementById('erpAttachmentPreviewModal');
    const body = document.getElementById('erp-attachment-preview-body');
    const dl = document.getElementById('erp-attachment-preview-download') as HTMLAnchorElement | null;
    if (!modalEl || !body || !dl) return;
    dl.href = file.download_url;
    erpSyncAttachmentPreviewActions(null);  // 앞서 연 첨부의 삭제 · 제품 연결 단추를 감춘다
    setHtml(body, htmlAsWritten`
<img src="${file.view_url}" alt="${file.name}" class="img-fluid rounded erp-attachment-preview-img" draggable="false">
<div class="small text-muted mt-2 erp-attachment-preview-caption">${file.name}</div>`);
    ask<BindImageZoom>('fomsBindAttachmentPreviewImageZoom')?.(body, {
        ensureModalReset: erpEnsureAttachmentPreviewModalZoomReset,
        fullscreen: () => fullscreenPayload(file)
    });
    erpEnsureAttachmentPreviewModalZoomReset();
    // 주문서 화면에는 부트스트랩 5 가 늘 실려 있다.
    window.bootstrap!.Modal!.getOrCreateInstance!(modalEl).show();
}

const count = () => files.length;

export function startAsRounds(): void {
  if (window.erpAsRounds) return;

  document.addEventListener('click', (ev) => { // perf-ok: window.erpAsRounds 가 이미 있으면 여기까지 오지 않아 탭마다 한 번만 묶는다
      const target = ev.target as Element;
      const btn = target.closest && target.closest<HTMLElement>('[data-as-round-file]');
      const file = btn && files[Number(btn.dataset.asRoundFile)];
      if (file) open(file);
  });

  offer('erpAsRounds', { set: set, count: count, sectionHtml: sectionHtml }, { forOldScripts: true });
}
