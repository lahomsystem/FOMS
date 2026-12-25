/** 복사한 그림을 붙여 넣어 올린다. */
import { erpAppendAsReceiveFiles } from './as-receive-files';
import { erpUploadCommonAttachmentFiles } from './attachment-upload';
import { erpAttachmentsSetStatus } from './attachments';
import { erpUploadItemAttachments } from './item-attachments';

function erpBuildClipboardImageFilename(file, index) {
    const now = new Date();
    const stamp = [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, '0'),
        String(now.getDate()).padStart(2, '0')
    ].join('') + '-' + [
        String(now.getHours()).padStart(2, '0'),
        String(now.getMinutes()).padStart(2, '0'),
        String(now.getSeconds()).padStart(2, '0')
    ].join('');
    const mime = String(file?.type || '').toLowerCase();
    const ext = mime === 'image/jpeg' ? 'jpg'
        : mime === 'image/webp' ? 'webp'
            : mime === 'image/gif' ? 'gif'
                : 'png';
    const suffix = index > 0 ? '-' + (index + 1) : '';
    return `capture-${stamp}${suffix}.${ext}`;
}

function erpGetClipboardImageFiles(event) {
    const items = event && event.clipboardData && event.clipboardData.items;
    if (!items || !items.length) return [];
    const files = [];
    for (let i = 0; i < items.length; i++) {
        const item = items[i];
        if (!item || item.kind !== 'file' || !String(item.type || '').startsWith('image/')) {
            continue;
        }
        const rawFile = item.getAsFile();
        if (!rawFile) continue;
        const type = rawFile.type || item.type || 'image/png';
        const name = erpBuildClipboardImageFilename({ type }, files.length);
        try {
            files.push(new File([rawFile], name, { type: type, lastModified: Date.now() }));
        } catch (_) {
            files.push(rawFile);
        }
    }
    return files;
}

function erpFindAttachmentPasteZone(target) {
    if (!target || typeof target.closest !== 'function') return null;
    return target.closest('[data-erp-attachment-paste-zone]');
}

function erpSetAttachmentPasteZoneActive(zone, isActive) {
    if (!zone) return;
    zone.classList.toggle('border-primary', !!isActive);
    zone.classList.toggle('shadow-sm', !!isActive);
    zone.style.borderColor = isActive ? '#0d6efd' : '';
    zone.style.boxShadow = isActive ? '0 0 0 0.2rem rgba(13,110,253,0.18)' : '';
    zone.style.backgroundColor = isActive ? '#eef6ff' : '';
}

async function erpHandleAttachmentPaste(event) {
    const zone = erpFindAttachmentPasteZone(event.target) || erpFindAttachmentPasteZone(document.activeElement);
    if (!zone) return;
    const files = erpGetClipboardImageFiles(event);
    if (!files.length) return;
    event.preventDefault();
    if (zone.getAttribute('data-erp-attachment-paste-zone') === 'item') {
        const row = zone.closest('.erp-item-row');
        const rows = Array.from(document.querySelectorAll('.erp-item-row'));
        const itemIndex = row ? rows.indexOf(row) : -1;
        if (itemIndex < 0) {
            erpAttachmentsSetStatus('붙여넣을 제품 항목을 찾지 못했습니다.', true);
            return;
        }
        await erpUploadItemAttachments(itemIndex, files);
        return;
    }
    if (zone.getAttribute('data-erp-attachment-paste-zone') === 'as-receive') {
        erpAppendAsReceiveFiles(files);
        return;
    }
    await erpUploadCommonAttachmentFiles(files, {
        statusVerb: '붙여넣은 이미지 업로드',
        doneVerb: '붙여넣은 이미지 업로드 완료'
    });
}

// =====================================================
// AS접수 모달 클립보드 이미지 붙여넣기 (전면 재설계)
// =====================================================
// 설계 원칙
//   1) #asReceiveModal은 #erp-order DOM 바깥(sibling) → root paste 핸들러 불가
//   2) paste는 DOM 조상 체인을 따라 버블링 → focus가 modal 안에 있어야 modal 리스너 발화
//   3) document 레벨 paste 금지(테스트 계약: scoped only)
//
// 4중 focus 안전망 — focus를 zone에 공격적으로 강제하여 paste 수신 보장
//   [A] shown.bs.modal           → zone.focus()
//   [B] fileInput.mousedown      → preventDefault (포커스 이탈 차단)
//   [C] fileInput.click          → setTimeout으로 다이얼로그 종료 후 zone 재포커스
//   [D] modal.click (비입력)     → zone 재포커스 (백드롭/빈영역 클릭 대응)
//
// paste 흐름
//   Ctrl+V → focus한 element(보장: zone 또는 modal 내부)에서 paste fire
//   → modal로 버블링 → 핸들러가 image item 추출 → erpAppendAsReceiveFiles
//   textarea/text input에 focus한 경우는 early return → 일반 텍스트 붙여넣기 정상 동작
function erpBindAsReceiveModalPaste() {
    const modal = document.getElementById('asReceiveModal');
    if (!modal || modal._erpAsReceivePasteBound) return;
    modal._erpAsReceivePasteBound = true;

    const zone = modal.querySelector('[data-erp-attachment-paste-zone="as-receive"]');
    const fileInput = modal.querySelector('#as-receive-files');
    if (!zone) return;

    const focusZone = function () {
        if (!modal.classList.contains('show')) return;
        try { zone.focus({ preventScroll: true }); } catch (_) { zone.focus(); }
    };

    // [A] 모달 열림 → zone 자동 포커스
    modal.addEventListener('shown.bs.modal', focusZone);

    // [B][C] 파일 인풋 포커스 이탈 차단 + 다이얼로그 종료 후 zone 복귀
    if (fileInput) {
        fileInput.addEventListener('mousedown', function (e) { e.preventDefault(); });
        fileInput.addEventListener('click', function () {
            setTimeout(focusZone, 250);
        });
    }

    // [D] 모달 빈 영역 클릭 → zone 재포커스 (입력 요소는 제외)
    modal.addEventListener('click', function (event) {
        const tgt = event.target;
        if (!tgt) return;
        if (tgt.closest('textarea,input,button,a,select,[data-bs-dismiss],[role="button"]')) return;
        focusZone();
    });

    // Modal-scoped paste 리스너 (document 레벨 아님 → 테스트 계약 충족)
    modal.addEventListener('paste', function (event) {
        const ae = document.activeElement;
        if (ae) {
            const tag = ae.tagName;
            const type = (ae.type || '').toLowerCase();
            // 텍스트 입력 영역에서는 일반 텍스트 붙여넣기 허용
            if (tag === 'TEXTAREA' || (tag === 'INPUT' && type !== 'file')) return;
        }
        const files = erpGetClipboardImageFiles(event);
        if (!files.length) return;
        event.preventDefault();
        event.stopPropagation();
        erpAppendAsReceiveFiles(files);
        erpSetAttachmentPasteZoneActive(zone, true);
        setTimeout(function () { erpSetAttachmentPasteZoneActive(zone, false); }, 800);
    });

    // Zone 포커스 시각 피드백
    zone.addEventListener('focus', function () { erpSetAttachmentPasteZoneActive(zone, true); });
    zone.addEventListener('blur', function () { erpSetAttachmentPasteZoneActive(zone, false); });
}

export function erpBindAttachmentPasteUpload() {
    const root = document.getElementById('erp-order');
    if (!root || root._erpPasteUploadBound) return;
    root._erpPasteUploadBound = true;
    root.addEventListener('paste', erpHandleAttachmentPaste);
    root.addEventListener('click', function (event) {
        const zone = erpFindAttachmentPasteZone(event.target);
        if (!zone || (event.target && event.target.closest('button,a,input,select,textarea'))) return;
        try { zone.focus({ preventScroll: true }); } catch (_) { zone.focus(); }
    });
    root.addEventListener('focusin', function (event) {
        const zone = erpFindAttachmentPasteZone(event.target);
        if (zone) erpSetAttachmentPasteZoneActive(zone, true);
    });
    root.addEventListener('focusout', function (event) {
        const zone = erpFindAttachmentPasteZone(event.target);
        if (zone) erpSetAttachmentPasteZoneActive(zone, false);
    });
    erpBindAsReceiveModalPaste();
}
