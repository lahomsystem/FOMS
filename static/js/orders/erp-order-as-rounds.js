/**
 * 주문 이미지 섹션 'AS' — 도면팀이 보낸 AS 도면을 차수별로 보여 준다(설계서 2026-12-24-as-request-drawer-flow §4, 시안 ③).
 *
 * 첨부가 아니라 읽기 전용이다. 그래서 첨부 목록(__erpAttachments)에 섞지 않는다 — 섞으면 삭제 · 제품 연결 ·
 * 사진 넘기기가 AS 도면에도 걸린다. erp-order-shared.js 의 erpRenderAttachments · erpLoadAttachments 가 부른다.
 */
(function () {
    'use strict';
    if (window.erpAsRounds) return;

    let rounds = [];
    let files = [];  // 화면 순서 그대로 편 목록 — 단추의 data-as-round-file 이 이 순번이다.

    function esc(value) {
        return String(value == null ? '' : value).replace(/&/g, '&amp;').replace(/</g, '&lt;')
            .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function set(list) {
        rounds = Array.isArray(list) ? list.filter((r) => r && Array.isArray(r.files) && r.files.length) : [];
        files = rounds.reduce((all, r) => all.concat(r.files), []);
    }

    function filePic(f, idx) {
        if (f.is_image) {
            return `<button type="button" class="foms-as-img__pic" data-as-round-file="${idx}" aria-label="${esc(f.name)} 크게 보기">
<img src="${esc(f.thumbnail_url || f.view_url)}" alt="${esc(f.name)}" loading="lazy" decoding="async"></button>`;
        }
        const kind = f.is_pdf ? 'PDF' : '파일';
        return `<button type="button" class="foms-as-img__pic foms-as-img__pic--pdf" data-as-round-file="${idx}" aria-label="${esc(f.name)} 보기">${kind}</button>`;
    }

    function roundsHtml() {
        let idx = -1;
        return rounds.map((r) => {
            const cards = r.files.map((f) => {
                idx += 1;
                return `
<div class="foms-as-img__card">
<span class="foms-as-img__badge">AS 도면</span>
${filePic(f, idx)}
<div class="foms-as-img__row"><span class="foms-as-img__name" title="${esc(f.filename)}">${esc(f.name)}</span>
<button type="button" class="foms-as-img__btn" data-as-round-file="${idx}">보기</button></div>
</div>`;
            }).join('');
            return `<div class="foms-as-img__sub">도면팀 AS 도면 · ${esc(r.no)}차 <small>${esc(r.sent_label)}</small></div>
<div class="foms-as-img__grid">${cards}</div>`;
        }).join('');
    }

    function photoPic(a) {
        const open = `onclick="erpOpenAttachmentPreview('${esc(a.id)}')"`;
        const name = esc(a.filename);
        if (a.file_type === 'image') {
            return `<button type="button" class="foms-as-img__pic" ${open} aria-label="${name} 크게 보기">
<img src="${esc(a.mid_url || a.thumbnail_view_url || a.view_url)}" alt="${name}" loading="lazy" decoding="async"></button>`;
        }
        if (a.file_type === 'video') {
            return `<div class="foms-as-img__pic"><video src="${esc(a.view_url)}" controls preload="metadata"></video></div>`;
        }
        return `<button type="button" class="foms-as-img__pic foms-as-img__pic--file" ${open} aria-label="${name} 보기">파일</button>`;
    }

    function photosHtml(photos) {
        if (!photos.length) return '';
        const cards = photos.map((a) => `
<div class="foms-as-img__card">
${erpAsKindBadgeHtml(a)}
${photoPic(a)}
<div class="foms-as-img__row"><span class="foms-as-img__name" title="${esc(a.filename)}">${esc(a.filename)}</span>
<span class="foms-as-img__btns"><button type="button" class="foms-as-img__btn" onclick="erpOpenAttachmentPreview('${esc(a.id)}')">보기</button>
<a class="foms-as-img__btn" href="${esc(a.download_url || '#')}" title="다운로드" aria-label="${esc(a.filename)} 다운로드" target="_blank" rel="noopener"><i class="fas fa-download"></i></a>
${erpCanDeleteAttachment(a) ? `<button type="button" class="foms-as-img__btn" onclick="erpDeleteAttachment('${esc(a.id)}')">삭제</button>` : ''}</span></div>
</div>`).join('');
        return `<div class="foms-as-img__sub">AS 사진</div><div class="foms-as-img__grid">${cards}</div>`;
    }

    /** AS 무리 전체(머리 줄 + 차수별 도면 + AS 사진). 숫자는 도면과 사진을 합한 수다. */
    function sectionHtml(label, photos) {
        return `
<div class="col-12 foms-as-img">
<div class="d-flex justify-content-between align-items-center mb-1 mt-2">
    <div class="fw-semibold">${esc(label)}</div>
    <span class="badge bg-primary">${files.length + photos.length}</span>
</div>
${roundsHtml()}${photosHtml(photos)}
</div>`;
    }

    /** 넘기기 목록은 AS 도면 그림끼리만 — 첨부 사진과 섞지 않는다. */
    function fullscreenPayload(file) {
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

    function open(file) {
        if (!file.is_image) {
            // PDF 는 브라우저가 바로 보여 준다 — 확대 창은 그림 전용이라 새 창으로 연다.
            window.open(file.view_url, '_blank', 'noopener');
            return;
        }
        const modalEl = document.getElementById('erpAttachmentPreviewModal');
        const body = document.getElementById('erp-attachment-preview-body');
        const dl = document.getElementById('erp-attachment-preview-download');
        if (!modalEl || !body || !dl) return;
        dl.href = file.download_url;
        erpSyncAttachmentPreviewActions(null);  // 앞서 연 첨부의 삭제 · 제품 연결 단추를 감춘다
        body.innerHTML = `
<img src="${esc(file.view_url)}" alt="${esc(file.name)}" class="img-fluid rounded erp-attachment-preview-img" draggable="false">
<div class="small text-muted mt-2 erp-attachment-preview-caption">${esc(file.name)}</div>`;
        if (typeof window.fomsBindAttachmentPreviewImageZoom === 'function') {
            window.fomsBindAttachmentPreviewImageZoom(body, {
                ensureModalReset: erpEnsureAttachmentPreviewModalZoomReset,
                fullscreen: () => fullscreenPayload(file)
            });
        }
        erpEnsureAttachmentPreviewModalZoomReset();
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }

    document.addEventListener('click', (ev) => {
        const btn = ev.target.closest && ev.target.closest('[data-as-round-file]');
        const file = btn && files[Number(btn.dataset.asRoundFile)];
        if (file) open(file);
    });

    window.erpAsRounds = { set: set, count: () => files.length, sectionHtml: sectionHtml };
})();
