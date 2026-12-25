/** 견적서를 불러와 화면에 채우고 고친다. */
import { offer } from '../../shell/hub';
import { _MOBILE_ESTIMATE_MQ, _captureEstimateDataUrl, _waitForPreviewImageReady } from './capture';
import {
  _applyCompanyInfo,
  _applyCustomerInfo,
  _applyEstimateLogo,
  _applyEstimateStamp,
  _applyPaymentAccountsOnly,
  _applyPaymentInfo,
} from './sheet';
import {
  _appendManualCell,
  _canShareEstimateFile,
  _cloneManualRows,
  _ensureEstimatePreviewModalZoomReset,
  _estimateImageToFile,
  _fmtMoney,
  _getEstimatePreviewState,
  _getOrderId,
  _hideSection,
  _isEmbeddedEstimate,
  _isErpEnabled,
  _isIosLike,
  _isMobileEstimateView,
  _makeCellInput,
  _makeManualRowId,
  _manualRowsFromResponse,
  _showSection,
} from './words';

let _estimateCacheLoaded = false;
let _dirty = true; // 첫 진입 시 항상 새로 로드
let _paymentInfoVariants = null;
let _companyInfoVariants = null;
let _lastIsLahom = false;
let _lastFactory2 = false;

let _mobilePreviewBound = false;
let _mobilePreviewDataUrl = '';
let _mobilePreviewCapturePromise = null;
let _mobilePreviewFallbackActive = false;
let _estimateItems = [];
let _estimateManualRows = [];
let _manualRowsBound = false;
let _manualRowsSaveTimer = null;
const _MANUAL_ROWS_SAVE_DELAY_MS = 600;

function _setMobilePreviewUrl(url) {
    if (
        _mobilePreviewDataUrl
        && _mobilePreviewDataUrl.indexOf('blob:') === 0
        && typeof URL !== 'undefined'
        && typeof URL.revokeObjectURL === 'function'
    ) {
        URL.revokeObjectURL(_mobilePreviewDataUrl);
    }
    _mobilePreviewDataUrl = url || '';
}

function _setMobileCaptureFallback(active, message) {
    const fallbackMsg = document.getElementById('est-mobile-preview-fallback-msg');
    if (fallbackMsg && message) {
        fallbackMsg.textContent = message;
    }

    _mobilePreviewFallbackActive = !!active;
    if (!_isMobileEstimateView()) {
        _hideSection('est-mobile-preview-fallback');
        return;
    }

    if (_mobilePreviewFallbackActive) {
        _hideSection('est-mobile-preview');
        _showSection('est-mobile-preview-fallback');
        _showSection('est-viewport');
    } else {
        _hideSection('est-mobile-preview-fallback');
        if (!_isIosLike()) {
            _hideSection('est-viewport');
        }
    }
}

function _applyEstimateViewMode() {
    if (_isMobileEstimateView()) {
        if (_mobilePreviewFallbackActive || _isIosLike()) {
            _showSection('est-mobile-preview-fallback');
            _showSection('est-viewport');
            if (!_mobilePreviewFallbackActive) {
                _hideSection('est-mobile-preview-fallback');
            }
        } else {
            _hideSection('est-mobile-preview-fallback');
            _hideSection('est-viewport');
        }
    } else {
        _hideSection('est-mobile-preview');
        _hideSection('est-mobile-preview-fallback');
        _showSection('est-viewport');
    }
}

function _refreshMobilePreview() {
    if (!_isMobileEstimateView()) return Promise.resolve();

    const card = document.getElementById('est-mobile-preview');
    const img = document.getElementById('est-mobile-preview-img');
    if (!card || !img) return Promise.resolve();

    _hideSection('est-mobile-preview');
    _setMobileCaptureFallback(false);
    _setMobilePreviewUrl('');

    if (_isIosLike()) {
        _showSection('est-viewport');
        return Promise.resolve();
    }

    if (_mobilePreviewCapturePromise) return _mobilePreviewCapturePromise;

    _mobilePreviewCapturePromise = _captureEstimateDataUrl({ preferBlobUrl: true }).then(function (dataUrl) {
        if (!dataUrl) {
            _setMobileCaptureFallback(true, 'iPhone/Safari에서 이미지 미리보기를 만들 수 없어 원본 견적서를 표시합니다.');
            return;
        }
        _setMobilePreviewUrl(dataUrl);
        img.alt = '견적서 미리보기';
        return _waitForPreviewImageReady(img, dataUrl).then(function (ready) {
            if (!ready) {
                _setMobilePreviewUrl('');
                _setMobileCaptureFallback(true, '이미지 미리보기 표시 중 오류가 발생하여 원본 견적서를 표시합니다.');
                return;
            }
            _showSection('est-mobile-preview');
        });
    }).catch(function (err) {
        console.error('[estimate-preview] mobile capture error:', err);
        _setMobileCaptureFallback(true, '이미지 미리보기 생성 중 오류가 발생하여 원본 견적서를 표시합니다.');
    }).finally(function () {
        _mobilePreviewCapturePromise = null;
    });

    return _mobilePreviewCapturePromise;
}

function _bindEstimatePreviewImageZoom(bodyEl) {
    if (typeof window.fomsBindAttachmentPreviewImageZoom !== 'function') return;
    window.fomsBindAttachmentPreviewImageZoom(bodyEl, {
        ensureModalReset: _ensureEstimatePreviewModalZoomReset
    });
}

function _openEstimatePreviewModal(opts) {
    opts = opts || {};
    const modalEl = document.getElementById('erpEstimatePreviewModal');
    const body = document.getElementById('erp-estimate-preview-body');
    if (!modalEl || !body) return;

    function showModal(dataUrl) {
        if (!dataUrl) return;
        const hintHtml = opts.hint
            ? '<p class="text-muted small text-center mb-2">' + opts.hint + '</p>'
            : '';
        body.innerHTML = hintHtml
            + '<img src="' + dataUrl + '" alt="견적서" class="img-fluid rounded erp-attachment-preview-img" draggable="false">';
        _bindEstimatePreviewImageZoom(body);
        _ensureEstimatePreviewModalZoomReset();
        _setupEstimatePreviewSaveBtn(dataUrl, opts.filename);
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }

    if (opts.dataUrl) {
        showModal(opts.dataUrl);
        return;
    }

    if (_mobilePreviewDataUrl) {
        showModal(_mobilePreviewDataUrl);
        return;
    }

    _refreshMobilePreview().then(function () {
        showModal(_mobilePreviewDataUrl);
    });
}

/**
 * 모달 안의 '사진에 저장' 버튼을 이번 이미지에 맞춰 준비한다.
 *
 * 공유는 **버튼 탭이라는 새 사용자 제스처 안에서** 불러야 한다. 저장 버튼 탭 → 비동기
 * 캡처 → share() 순서로는 iOS 가 사용자 활성화를 잃었다고 보고 공유 시트를 안 연다.
 * 캡처는 이미 끝난 뒤 이 모달이 뜨므로, 여기서 버튼만 걸어 두면 활성화가 살아 있다.
 *
 * @param {string} imageUrl 캡처 이미지 URL(data:/blob:).
 * @param {string} [filename] 저장 파일명.
 */
function _setupEstimatePreviewSaveBtn(imageUrl, filename) {
    const btn = document.getElementById('btn-est-preview-save');
    if (!btn) return;

    // 파일 공유를 못 하는 브라우저(데스크톱 크롬 등)에서는 버튼 자체를 숨긴다 —
    // 눌러도 아무 일이 없는 버튼을 주면 "저장이 안 된다"는 같은 신고가 반복된다.
    if (!_canShareEstimateFile()) {
        btn.hidden = true;
        return;
    }
    btn.hidden = false;
    btn.disabled = false;
    btn.dataset.estImageUrl = imageUrl;
    btn.dataset.estFilename = filename || '견적서.png';

    if (btn.dataset.estSaveBound === '1') return;
    btn.dataset.estSaveBound = '1';
    btn.addEventListener('click', function () {
        _shareEstimateImage(btn);
    });
}

function _shareEstimateImage(btn) {
    const imageUrl = btn.dataset.estImageUrl || '';
    const filename = btn.dataset.estFilename || '견적서.png';
    if (!imageUrl) return;

    const originalHTML = btn.innerHTML;
    btn.disabled = true;
    _estimateImageToFile(imageUrl, filename)
        .then(function (file) {
            if (!navigator.canShare({ files: [file] })) {
                throw new Error('이 브라우저가 이미지 공유를 지원하지 않습니다.');
            }
            return navigator.share({ files: [file], title: filename });
        })
        .catch(function (err) {
            // 사용자가 공유 시트를 닫은 것은 실패가 아니다.
            if (err && err.name === 'AbortError') return;
            console.error('[estimate-preview] 사진 저장 공유 실패:', err);
            alert(
                '사진에 저장하지 못했습니다.\n'
                + '이미지를 길게 눌러 저장하거나 화면 캡처를 이용해 주세요.\n'
                + (err && err.message ? err.message : String(err))
            );
        })
        .finally(function () {
            btn.disabled = false;
            btn.innerHTML = originalHTML;
        });
}

function _bindEstimateMobilePreview() {
    if (_mobilePreviewBound) return;
    const card = document.getElementById('est-mobile-preview');
    if (!card) return;

    card.addEventListener('click', function () {
        _openEstimatePreviewModal();
    });
    card.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            _openEstimatePreviewModal();
        }
    });

    _mobilePreviewBound = true;
}

function _bindEstimateViewModeListener() {
    if (typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia(_MOBILE_ESTIMATE_MQ);
    if (typeof mq.addEventListener === 'function') {
        mq.addEventListener('change', _handleEstimateViewModeChange);
    } else if (typeof mq.addListener === 'function') {
        mq.addListener(_handleEstimateViewModeChange);
    }
}

function _handleEstimateViewModeChange() {
    _applyEstimateViewMode();
    if (_estimateCacheLoaded && _isMobileEstimateView()) {
        _refreshMobilePreview();
    }
}

function _syncManualRowsToStructured() {
    const preview = _getEstimatePreviewState();
    preview.manual_rows = _cloneManualRows(_estimateManualRows);
}

function _setManualRowsDirty() {
    _dirty = true;
    _setMobilePreviewUrl('');
    _mobilePreviewFallbackActive = false;
    _syncManualRowsToStructured();
}

function _scheduleManualRowsSave() {
    _setManualRowsDirty();
    window.clearTimeout(_manualRowsSaveTimer);
    _manualRowsSaveTimer = window.setTimeout(function () {
        if (typeof window.erpSaveStructured !== 'function') return;
        window.erpSaveStructured({ redirect: false, _skipValidation: true })
            .catch(function (err) {
                console.error('[estimate-preview] 수동 행 저장 실패:', err);
            });
    }, _MANUAL_ROWS_SAVE_DELAY_MS);
}

function _getOriginalEstimateItems(items) {
    return (items || []).filter(function (item) {
        return !item || item.source !== 'manual';
    });
}

function _getManualRowsForIndex(afterIndex) {
    return _estimateManualRows.filter(function (row) {
        return Number(row.after_index) === Number(afterIndex);
    });
}

function _appendManualRow(tbody, row) {
    const tr = document.createElement('tr');
    tr.className = 'erp-est-manual-row';
    tr.setAttribute('data-est-manual-id', row.id);

    const tdName = document.createElement('td');
    const nameWrap = document.createElement('div');
    nameWrap.className = 'erp-est-manual-name-wrap';
    nameWrap.appendChild(_makeCellInput(row, 'product_name', false));

    const deleteBtn = document.createElement('button');
    deleteBtn.type = 'button';
    deleteBtn.className = 'erp-est-manual-delete erp-est-edit-control';
    deleteBtn.setAttribute('data-est-delete-manual-id', row.id);
    deleteBtn.setAttribute('title', '행 삭제');
    deleteBtn.setAttribute('aria-label', '수동 행 삭제');
    deleteBtn.innerHTML = '<i class="fas fa-trash-alt"></i>';
    nameWrap.appendChild(deleteBtn);

    tdName.appendChild(nameWrap);
    tr.appendChild(tdName);
    _appendManualCell(tr, row, 'spec', 'erp-est-td-spec', true);
    _appendManualCell(tr, row, 'color', '', false);
    _appendManualCell(tr, row, 'quantity', '', false);
    _appendManualCell(tr, row, 'amount', 'text-end', false);
    tbody.appendChild(tr);
}

function _appendAddControlRow(tbody, afterIndex) {
    const tr = document.createElement('tr');
    tr.className = 'erp-est-add-row erp-est-edit-control';
    const td = document.createElement('td');
    td.colSpan = 5;

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'erp-est-add-row-btn';
    btn.setAttribute('data-est-add-after-index', String(afterIndex));
    btn.setAttribute('title', '행 추가');
    btn.setAttribute('aria-label', '수동 행 추가');
    btn.innerHTML = '<i class="fas fa-plus"></i>';

    td.appendChild(btn);
    tr.appendChild(td);
    tbody.appendChild(tr);
}

function _renderReadOnlyItemRow(tbody, item) {
    const tr = document.createElement('tr');

    const tdName = document.createElement('td');
    tdName.textContent = item.product_name || '-';
    tr.appendChild(tdName);

    const tdSpec = document.createElement('td');
    tdSpec.textContent = item.spec || '-';
    tdSpec.className = 'erp-est-td-spec';
    tr.appendChild(tdSpec);

    const tdColor = document.createElement('td');
    tdColor.textContent = item.color || '-';
    tr.appendChild(tdColor);

    const tdQty = document.createElement('td');
    tdQty.textContent = item.quantity || 1;
    tr.appendChild(tdQty);

    const tdAmount = document.createElement('td');
    tdAmount.textContent = _fmtMoney(item.amount || item.unit_price || 0);
    tdAmount.className = 'text-end';
    tr.appendChild(tdAmount);

    tbody.appendChild(tr);
}

function _renderManualRowsForIndex(tbody, afterIndex) {
    _getManualRowsForIndex(afterIndex).forEach(function (row) {
        _appendManualRow(tbody, row);
    });
}

function _renderItems(items, estimatePreview) {
    const tbody = document.getElementById('est-items-tbody');
    const emptyRow = document.getElementById('est-items-empty');
    if (!tbody) return;

    tbody.querySelectorAll('tr:not(#est-items-empty)').forEach(function (r) { r.remove(); });
    _estimateItems = _getOriginalEstimateItems(items);
    _estimateManualRows = _manualRowsFromResponse(items, estimatePreview);
    _syncManualRowsToStructured();

    if (_estimateItems.length === 0 && _estimateManualRows.length === 0) {
        if (emptyRow) emptyRow.classList.remove('erp-est-hidden');
        _appendAddControlRow(tbody, -1);
        return;
    }
    if (emptyRow) emptyRow.classList.add('erp-est-hidden');

    _renderManualRowsForIndex(tbody, -1);
    if (_estimateItems.length === 0) {
        _appendAddControlRow(tbody, -1);
        return;
    }
    _estimateItems.forEach(function (item, idx) {
        _renderReadOnlyItemRow(tbody, item);
        _renderManualRowsForIndex(tbody, idx);
        _appendAddControlRow(tbody, idx);
    });
}

function _addManualRow(afterIndex) {
    _estimateManualRows.push({
        id: _makeManualRowId(),
        after_index: Number.isInteger(Number(afterIndex)) ? Number(afterIndex) : -1,
        product_name: '',
        spec: '',
        color: '',
        quantity: '',
        amount: '',
        affects_total: false
    });
    _renderItems(_estimateItems, { manual_rows: _estimateManualRows });
    _scheduleManualRowsSave();
    if (typeof window.scheduleEstimateColumnRefresh === 'function') {
        window.scheduleEstimateColumnRefresh();
    }
}

function _deleteManualRow(rowId) {
    _estimateManualRows = _estimateManualRows.filter(function (row) {
        return row.id !== rowId;
    });
    _renderItems(_estimateItems, { manual_rows: _estimateManualRows });
    _scheduleManualRowsSave();
    if (typeof window.scheduleEstimateColumnRefresh === 'function') {
        window.scheduleEstimateColumnRefresh();
    }
}

function _updateManualRow(rowId, field, value) {
    _estimateManualRows.forEach(function (row) {
        if (row.id === rowId) {
            row[field] = value;
        }
    });
    _scheduleManualRowsSave();
}

function _bindManualRows() {
    if (_manualRowsBound) return;
    const tbody = document.getElementById('est-items-tbody');
    if (!tbody) return;

    tbody.addEventListener('click', function (e) {
        const addBtn = e.target && e.target.closest('[data-est-add-after-index]');
        if (addBtn) {
            _addManualRow(addBtn.getAttribute('data-est-add-after-index'));
            return;
        }

        const deleteBtn = e.target && e.target.closest('[data-est-delete-manual-id]');
        if (deleteBtn) {
            _deleteManualRow(deleteBtn.getAttribute('data-est-delete-manual-id'));
        }
    });

    tbody.addEventListener('input', function (e) {
        const target = e.target;
        if (!target || !target.matches('[data-est-manual-field][data-est-manual-id]')) return;
        _updateManualRow(
            target.getAttribute('data-est-manual-id'),
            target.getAttribute('data-est-manual-field'),
            target.value || ''
        );
    });

    _manualRowsBound = true;
}

function erpApplyEstimateFactory2Variant(factory2) {
    _lastFactory2 = !!factory2;
    const logoOpts = { isLahom: _lastIsLahom, factory2: _lastFactory2 };
    if (_companyInfoVariants) {
        const ci = factory2 ? _companyInfoVariants.factory2 : _companyInfoVariants.default;
        if (ci) {
            _applyCompanyInfo(ci, logoOpts);
        } else {
            _applyEstimateLogo(logoOpts);
            _applyEstimateStamp(logoOpts);
        }
    } else {
        _applyEstimateLogo(logoOpts);
        _applyEstimateStamp(logoOpts);
    }
    if (_paymentInfoVariants) {
        const pi = factory2 ? _paymentInfoVariants.factory2 : _paymentInfoVariants.default;
        if (pi) {
            _applyPaymentAccountsOnly(pi);
        }
    }
}

async function _afterEstimateRendered() {
    _applyEstimateViewMode();

    if (typeof window.scheduleEstimateColumnRefresh === 'function') {
        window.scheduleEstimateColumnRefresh();
    }

    if (_isMobileEstimateView()) {
        await _refreshMobilePreview();
    }
}

async function erpLoadEstimatePreview() {
    if (!_isErpEnabled()) return;
    const orderId = _getOrderId();
    if (!orderId || orderId === 0) {
        _hideSection('est-loading');
        _hideSection('est-viewport');
        _hideSection('est-mobile-preview');
        _hideSection('est-mobile-preview-fallback');
        _showSection('est-empty');
        return;
    }

    if (_estimateCacheLoaded) return;

    _hideSection('est-empty');
    _hideSection('est-viewport');
    _hideSection('est-mobile-preview');
    _hideSection('est-mobile-preview-fallback');
    _mobilePreviewFallbackActive = false;
    _showSection('est-loading');

    try {
        const res = await fetch('/api/orders/' + orderId + '/estimate-preview');
        _hideSection('est-loading');

        if (!res.ok) {
            _showSection('est-empty');
            return;
        }

        const data = await res.json();

        if (!data.success) {
            _showSection('est-empty');
            const emptyMsg = document.getElementById('est-empty-msg');
            if (emptyMsg) emptyMsg.textContent = data.error || '견적서 데이터를 불러올 수 없습니다.';
            return;
        }

        const d = data.data || {};
        _lastIsLahom = !!d.is_lahom;
        _lastFactory2 = !!d.factory2;
        _companyInfoVariants = d.company_info_variants || null;
        _paymentInfoVariants = d.payment_info_variants || null;
        _applyCompanyInfo(d.company_info || {}, { isLahom: _lastIsLahom, factory2: _lastFactory2 });
        _applyCustomerInfo(d);
        _renderItems(d.items, d.estimate_preview || {});
        _applyPaymentInfo(d, d.payment_info || {});

        _estimateCacheLoaded = true;
        _dirty = false;
        _setMobilePreviewUrl('');

        const toolbar = document.getElementById('est-toolbar');
        const exportBtn = document.getElementById('btn-est-export');
        const channelPushBtn = document.getElementById('btn-est-channel-push');
        if (toolbar) toolbar.classList.remove('erp-est-hidden');
        if (exportBtn) exportBtn.disabled = false;
        if (channelPushBtn) channelPushBtn.disabled = false;

        await _afterEstimateRendered();

    } catch (err) {
        _hideSection('est-loading');
        _showSection('est-empty');
        console.error('[estimate-preview] fetch error:', err);
    }
}

function erpInvalidateEstimateCache() {
    _estimateCacheLoaded = false;
    _dirty = true;
    _paymentInfoVariants = null;
    _companyInfoVariants = null;
    _setMobilePreviewUrl('');
    _mobilePreviewFallbackActive = false;
}

// 견적서 캡처 결과를 실제 PNG Blob으로 얻는다(blob: URL 경유로 base64 확장 회피).
async function _captureEstimateBlob() {
    const url = await _captureEstimateDataUrl({ preferBlobUrl: true });
    if (!url) return null;
    try {
        const resp = await fetch(url);
        const blob = await resp.blob();
        return { blob: blob, url: url };
    } catch (err) {
        if (
            url.indexOf('blob:') === 0
            && typeof URL !== 'undefined'
            && typeof URL.revokeObjectURL === 'function'
        ) {
            URL.revokeObjectURL(url);
        }
        throw err;
    }
}

// 견적서 이미지를 채널톡 견적서 방으로 전송한다.
// 재전송(이전 전송 이력) 시 변경 내용 입력 후 전송하며, 서버 400(재전송 note 필수)
// 응답 시 클라 상태 동기화 후 modal 1회 재시도(영발/발주 PUSH와 동일 UX).
async function _runEstimateChannelPush(btn, resendState) {
    const retryState = resendState || { resendRecoveryUsed: false };

    const orderId = _getOrderId();
    // 영발/발주 PUSH와 동일하게 미저장 draft 주문에서는 전송을 막는다.
    // (라이브 DOM 캡처가 저장 데이터와 어긋난 채 채널톡에 전송되는 것을 방지)
    if (
        !orderId
        || (typeof window.erpIsDraftBackedOrder === 'function' && window.erpIsDraftBackedOrder())
    ) {
        if (typeof window.erpCanUsePersistedOrderAction === 'function') {
            window.erpCanUsePersistedOrderAction('견적서 전송은');
        } else {
            alert('주문을 먼저 저장한 후 견적서를 전송할 수 있습니다.');
        }
        return;
    }
    if (!document.getElementById('est-document')) {
        alert('견적서가 로드되지 않았습니다.');
        return;
    }

    let changeNote = retryState.changeNote || null;
    if (
        !changeNote
        && typeof window.erpHasPriorChannelPush === 'function'
        && window.erpHasPriorChannelPush('estimate')
    ) {
        if (typeof window.erpPromptChannelPushResendNote !== 'function') return;
        changeNote = await window.erpPromptChannelPushResendNote('estimate');
        if (!changeNote) return;
    }

    const originalHtml = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 전송중...';

    let captured = null;
    try {
        captured = await _captureEstimateBlob();
        if (!captured || !captured.blob || !captured.blob.size) {
            throw new Error('견적서 이미지 생성 실패');
        }

        const form = new FormData();
        form.append('order_id', String(orderId));
        form.append('image', captured.blob, 'estimate.png');
        if (changeNote) form.append('change_note', changeNote);

        const resp = await fetch('/api/channel/push-estimate', { method: 'POST', body: form });
        const data = await resp.json();

        if (data.success) {
            if (typeof window.erpFollowRecordVersion === 'function') window.erpFollowRecordVersion(orderId, data);
            if (typeof window.erpMarkChannelPushSent === 'function') {
                window.erpMarkChannelPushSent('estimate', new Date().toISOString());
            }
            btn.innerHTML = '<i class="fas fa-check"></i> 전송완료';
            btn.classList.replace('erp-pro-btn--primary', 'erp-pro-btn--success');
            window.setTimeout(function () {
                btn.innerHTML = originalHtml;
                btn.classList.replace('erp-pro-btn--success', 'erp-pro-btn--primary');
                btn.disabled = false;
            }, 3000);
            return;
        }

        const errMsg = data.error || data.message || '알 수 없는 오류';
        if (
            !retryState.resendRecoveryUsed
            && typeof window.erpIsChannelPushResendNoteRequired === 'function'
            && window.erpIsChannelPushResendNoteRequired(errMsg)
        ) {
            if (typeof window.erpMarkChannelPushSent === 'function') {
                window.erpMarkChannelPushSent('estimate');
            }
            btn.innerHTML = originalHtml;
            btn.disabled = false;
            if (typeof window.erpPromptChannelPushResendNote !== 'function') return;
            const recoveryNote = await window.erpPromptChannelPushResendNote('estimate');
            if (!recoveryNote) return;
            return _runEstimateChannelPush(btn, {
                resendRecoveryUsed: true,
                changeNote: recoveryNote,
            });
        }

        alert('채널톡 전송 실패:\n' + errMsg);
        btn.innerHTML = originalHtml;
        btn.disabled = false;
    } catch (err) {
        console.error('[estimate-preview] 견적서 채널톡 전송 실패:', err);
        alert('견적서 전송 중 오류가 발생했습니다.\n' + (err && err.message ? err.message : String(err)));
        btn.innerHTML = originalHtml;
        btn.disabled = false;
    } finally {
        if (
            captured
            && captured.url
            && captured.url.indexOf('blob:') === 0
            && typeof URL !== 'undefined'
            && typeof URL.revokeObjectURL === 'function'
        ) {
            window.setTimeout(function () {
                URL.revokeObjectURL(captured.url);
            }, 1000);
        }
    }
}

function _bindChannelPushBtn() {
    const btn = document.getElementById('btn-est-channel-push');
    if (!btn || btn.dataset.chPushBound === '1') return;
    btn.dataset.chPushBound = '1';
    btn.addEventListener('click', function () {
        _runEstimateChannelPush(btn);
    });
}

function _bindExportBtn() {
    const btn = document.getElementById('btn-est-export');
    if (!btn) return;

    btn.addEventListener('click', async function () {
        const docEl = document.getElementById('est-document');
        if (!docEl) {
            alert('견적서가 로드되지 않았습니다.');
            return;
        }

        const originalHTML = btn.innerHTML;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 저장 중...';
        btn.disabled = true;

        try {
            const numEl = document.getElementById('est-estimate-number');
            const numText = (numEl && numEl.textContent.trim()) || '견적서';
            const filename = numText + '.png';

            // iOS Safari는 a[download]를 무시하므로(비동기 후 click은 활성화도 소실)
            // 캡처 이미지를 모달로 띄운다. 다만 iOS 는 data: URL 이미지를 길게 눌러도
            // 사진 앱에 저장하지 못한다(메뉴에 '사진에 저장'이 없거나 눌러도 안 들어간다)
            // — 공유 시트를 거쳐야 사진 보관함에 들어가므로 모달의 저장 버튼이 그 경로다.
            if (_isIosLike()) {
                const imgUrl = await _captureEstimateDataUrl({ preferBlobUrl: false });
                if (!imgUrl) {
                    throw new Error('이미지 생성 실패');
                }
                _openEstimatePreviewModal({
                    dataUrl: imgUrl,
                    filename: filename,
                    hint: _canShareEstimateFile()
                        ? "아래 '사진에 저장' 을 누르면 공유 시트에서 사진 보관함에 저장됩니다."
                        : "이미지를 길게 눌러 '사진에 저장'을 선택하세요."
                });
                return;
            }

            const dataUrl = await _captureEstimateDataUrl({ preferBlobUrl: true });
            if (!dataUrl) {
                throw new Error('이미지 생성 실패');
            }

            const link = document.createElement('a');
            link.download = filename;
            link.href = dataUrl;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            if (
                dataUrl.indexOf('blob:') === 0
                && typeof URL !== 'undefined'
                && typeof URL.revokeObjectURL === 'function'
            ) {
                window.setTimeout(function () {
                    URL.revokeObjectURL(dataUrl);
                }, 1000);
            }

        } catch (err) {
            console.error('[estimate-preview] 이미지 저장 실패:', err);
            if (_isIosLike()) {
                _setMobileCaptureFallback(
                    true,
                    'iPhone/Safari에서 이미지 저장용 캡처가 지연되어 원본 견적서를 표시합니다. 화면 캡처 또는 다시 시도를 이용해 주세요.'
                );
                return;
            }
            alert('이미지 저장 중 오류가 발생했습니다.\n' + (err && err.message ? err.message : String(err)));
        } finally {
            btn.innerHTML = originalHTML;
            btn.disabled = false;
        }
    });
}

function _init() {
    const tab = document.getElementById('erp-estimate-tab');
    if (!tab) return;

    _bindExportBtn();
    _bindChannelPushBtn();
    _bindManualRows();
    _bindEstimateMobilePreview();
    _bindEstimateViewModeListener();

    document.addEventListener('input', function (e) {
        const target = e.target;
        if (!target) return;
        const isErpField = target.dataset && 'erp' in target.dataset;
        const isFreeInputField = target.id === 'erp-free-input-text' || target.id === 'erp-free-input-amount';
        if (isErpField || isFreeInputField) {
            _dirty = true;
            _setMobilePreviewUrl('');
            _mobilePreviewFallbackActive = false;
        }
    }, true);

    tab.addEventListener('shown.bs.tab', async function () {
        if (!_dirty && _estimateCacheLoaded) {
            await _afterEstimateRendered();
            return;
        }

        _estimateCacheLoaded = false;
        _setMobilePreviewUrl('');
        _mobilePreviewFallbackActive = false;
        const orderId = _getOrderId();

        if (_dirty && orderId && orderId > 0 && typeof window.erpSaveStructured === 'function') {
            if (typeof window.erpIsDraftBackedOrder === 'function' && window.erpIsDraftBackedOrder()) {
                erpLoadEstimatePreview();
                return;
            }
            const custName = (document.getElementById('erp-customer-name')?.value || '').trim();
            if (!custName) {
                erpLoadEstimatePreview();
                return;
            }
            try {
                await window.erpSaveStructured({ redirect: false, _skipValidation: true });
            } catch (_e) {
                // 저장 실패 시 기존 서버 데이터로 폴백
            }
        }
        erpLoadEstimatePreview();
    });

    // embedded iframe: CSS가 pane을 강제 표시해도 shown.bs.tab 미발화 시 로드 보장.
    if (_isEmbeddedEstimate()) {
        setTimeout(function () {
            if (!_estimateCacheLoaded) {
                erpLoadEstimatePreview();
            }
        }, 50);
    }
}

export function startEstimatePreview(): void {
  offer('erpApplyEstimateFactory2Variant', erpApplyEstimateFactory2Variant, { forOldScripts: true });

  // 하위 호환: 결제정보만 전환하던 기존 호출부
  offer('erpApplyEstimatePaymentVariant', window.erpApplyEstimateFactory2Variant, { forOldScripts: true });

  offer('erpInvalidateEstimateCache', erpInvalidateEstimateCache, { forOldScripts: true });

  if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', _init);
  } else {
      _init();
  }
}
