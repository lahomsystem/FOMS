/** 주문서를 화면에 올린다. */
import {
  erpHasPriorChannelPush,
  erpIsChannelPushResendNoteRequired,
  erpMarkChannelPushSent,
  erpMountChannelPushResendModal,
  erpPromptChannelPushKind,
  erpPromptChannelPushResendNote,
} from '../panels/push-confirm';
import { erpBindAttachmentPasteUpload } from './attachment-paste';
import { erpUploadSelectedAttachments } from './attachment-upload';
import { erpLoadAttachments } from './attachments';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { erpBindAutosizeTextareas } from './item-rows';
import { _erpConsumeBootstrap, erpLoadStructured } from './load';
import { loadMeasurementPanel } from './measure-days';
import { erpSliceConversionTextForChannelPush } from './message-parts';
import { erpCopyToClipboard, erpGenerateConversionText } from './message';
import { erpSetStatus } from './notice';
import {
  ERP_ORDER_ENABLED,
  ORDER_ID,
  erpCanUsePersistedOrderAction,
  erpFollowRecordVersion,
  erpIsDraftBackedOrder,
  getErpOrderConfigElement,
  isErpOrderDraftMode,
  syncErpOrderGlobalsFromDom,
} from './order-id';
import { syncWorkflowStageByMeasurementDate, syncWorkflowStageByOrderer } from './orderer';
import { erpSaveStructured } from './save';
import {
  erpBindReceivedTimeControl,
  erpBindScheduleTimeControl,
  erpBindUrgentReasonControl,
  erpFormatHalfHourTime,
  erpSetReceivedTimeControlValue,
} from './times';

export function _erpMarkSurfaceReady() {
    // 시각 cloak(`[data-erp-surface]:not([data-erp-ready])`) 해제 — 1회성 래치.
    // `#erp-order` 탭 pane이 정식 cloak 대상이며, 초기 부트스트랩 적용/비적용
    // 경로 모두에서 반드시 호출돼야 사용자가 빈 화면에 머무르지 않는다.
    const pane = document.getElementById("erp-order");
    if (pane && !pane.dataset.erpReady) {
        pane.dataset.erpReady = "1";
    }
}

export function _erpLoadDeferredSurfaceDecorations() {
    if (!ERP_ORDER_ENABLED || !ORDER_ID) {
        return;
    }
    if (typeof erpLoadAttachments === 'function') {
        void (async () => {
            await erpLoadAttachments();
            if (typeof erpRenderItemAttachmentPanels === 'function') {
                erpRenderItemAttachmentPanels();
            }
        })();
    }
}

function _erpYieldForFirstPaint() {
    return new Promise(function (resolve) {
        if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
            window.requestAnimationFrame(function () {
                window.requestAnimationFrame(resolve);
            });
            return;
        }
        window.setTimeout(resolve, 0);
    });
}

export function fomsMountErpOrderSurface() {
    const config = getErpOrderConfigElement();
    if (!config) {
        _erpMarkSurfaceReady();
        return;
    }
    syncErpOrderGlobalsFromDom();
    if (!ERP_ORDER_ENABLED) {
        _erpMarkSurfaceReady();
        return;
    }

    const mountRoot = document.getElementById("erp-order") || config;
    if (mountRoot.dataset.erpOrderMounted === "1") {
        _erpMarkSurfaceReady();
        return;
    }
    mountRoot.dataset.erpOrderMounted = "1";
    if (typeof erpMountChannelPushResendModal === 'function') {
        erpMountChannelPushResendModal();
    }
    erpBindReceivedTimeControl();
    erpBindScheduleTimeControl('erp-measurement-time-select', 'erp-measurement-time');
    erpBindScheduleTimeControl('erp-construction-time-select', 'erp-construction-time');
    erpBindUrgentReasonControl();
    erpBindAutosizeTextareas(mountRoot);

    // 실패/예외 경로에서도 surface가 영구 hidden으로 남지 않도록 최후 failsafe.
    const _erpReadyFailsafeId = window.setTimeout(_erpMarkSurfaceReady, 3000);

    // 여러 날짜 달력(mode 'multiple')의 옵션 · 아래 [확인] 줄 · 폰 모양은 erp-date-multi.js(ErpDateMulti.attach)가 맡는다.

    /** 시공일 · 실측일 달력 칸마다 그날 건수(협력사 달력처럼) — /erp/dashboard/construction-day-counts.
     *  key: 'days'(시공) · 'measure_days'(실측). */
    function erpConstructionCountOptions(key) {
        const days = {};
        const loaded = {};
        function load(fp) {
            const month = fp.currentYear + '-' + String(fp.currentMonth + 1).padStart(2, '0');
            if (loaded[month]) return;
            loaded[month] = true;
            fetch('/erp/dashboard/construction-day-counts?month=' + month, { credentials: 'same-origin' })
                .then(function (resp) { return resp.json(); })
                .then(function (data) {
                    if (!data || !data.success) { loaded[month] = false; return; }
                    Object.assign(days, (data.data && data.data[key || 'days']) || {});
                    fp.redraw();
                })
                .catch(function () { loaded[month] = false; });
        }
        return {
            onReady: function (selectedDates, dateStr, instance) {
                load(instance);
            },
            onOpen: function (_d, _s, fp) { load(fp); },
            onMonthChange: function (_d, _s, fp) { load(fp); },
            onYearChange: function (_d, _s, fp) { load(fp); },
            onDayCreate: function (_d, _s, fp, el) {
                const count = days[fp.formatDate(el.dateObj, 'Y-m-d')];
                if (!count) return;
                const tag = document.createElement('span');
                tag.className = 'erp-fp-count';
                tag.textContent = count + '건';
                el.appendChild(tag);
            }
        };
    }

    function initErpMainDatePickers() {
        const mEl = document.getElementById('erp-measurement-date');
        const cEl = document.getElementById('erp-construction-date');
        if (typeof flatpickr !== 'function' || !window.ErpDateMulti) return;
        if (mEl && !mEl._flatpickr) {
            window._erpMeasurementDatePicker = window.ErpDateMulti.attach(mEl, {
                ...erpConstructionCountOptions('measure_days'),
                onChange: function () {
                    syncWorkflowStageByMeasurementDate();
                }
            });
        }
        if (cEl && !cEl._flatpickr) {
            window._erpConstructionDatePicker = window.ErpDateMulti.attach(cEl, erpConstructionCountOptions('days'));
        }
        const mOpen = document.getElementById('erp-measurement-date-open');
        const cOpen = document.getElementById('erp-construction-date-open');
        if (mOpen && window._erpMeasurementDatePicker && !mOpen._erpDateBound) {
            mOpen._erpDateBound = true;
            mOpen.addEventListener('click', function () { window._erpMeasurementDatePicker.open(); });
        }
        if (cOpen && window._erpConstructionDatePicker && !cOpen._erpDateBound) {
            cOpen._erpDateBound = true;
            cOpen.addEventListener('click', function () { window._erpConstructionDatePicker.open(); });
        }
        if (mEl && !mEl._erpStageSyncBound) {
            mEl._erpStageSyncBound = true;
            mEl.addEventListener('change', syncWorkflowStageByMeasurementDate);
            mEl.addEventListener('input', syncWorkflowStageByMeasurementDate);
        }
    }
    window.erpInitFlatpickrForItemRow = function (row) {
        if (typeof flatpickr !== 'function' || !window.ErpDateMulti) return;
        (row.querySelectorAll('.erp-item-date-multiple') || []).forEach(function (el) {
            window.ErpDateMulti.attach(el);
        });
    };

    document.getElementById('erp-attachments-upload-btn')?.addEventListener('click', function () {
        erpUploadSelectedAttachments(this);
    });
    document.getElementById('erp-attachments-input')?.addEventListener('change', function () {
        if (this.files && this.files.length > 0) {
            erpUploadSelectedAttachments(this);
        }
    });
    document.getElementById('erp-attachments-gallery-input')?.addEventListener('change', function () {
        if (this.files && this.files.length > 0) {
            erpUploadSelectedAttachments(this);
        }
    });
    erpBindAttachmentPasteUpload();
    document.getElementById('erp-gen-text-btn')?.addEventListener('click', erpGenerateConversionText);
    document.getElementById('erp-copy-text-btn')?.addEventListener('click', erpCopyToClipboard);

    document.getElementById('erp-channeltalk-push-btn')?.addEventListener('click', function() {
        return erpRunChannelPush(this, 'measurement');
    });
    document.getElementById('erp-channeltalk-push-drawing-btn')?.addEventListener('click', function() {
        return erpRunChannelPush(this, 'drawing');
    });
    document.getElementById('erp-channeltalk-push-as-btn')?.addEventListener('click', function() {
        return erpRunChannelPush(this, 'as');
    });
    document.getElementById('erp-channeltalk-push-measure-btn')?.addEventListener('click', function() {
        return erpRunChannelPush(this, 'measure_room');
    });

    // 모바일 하단 액션바는 폭이 좁아 PUSH 버튼 3개를 나란히 두면 정렬이 무너진다.
    // 대신 PUSH 버튼 하나로 종류 선택 시트를 띄우고, 고른 종류로 공용 핸들러를 실행한다.
    document.getElementById('erp-channeltalk-push-picker-btn')?.addEventListener('click', async function() {
        if (typeof erpPromptChannelPushKind !== 'function') return;
        const pushKind = await erpPromptChannelPushKind();
        if (!pushKind) return;
        return erpRunChannelPush(this, pushKind);
    });

    // "실측 끝 · 도면 넘기기"(erp-measure-done.js)가 저장 · 도면 넘기기 뒤 같은 영발 전송을 부른다.
    window.erpRunChannelPush = erpRunChannelPush;

    // 영발(measurement)/발주(drawing)/AS(as) PUSH 공용 핸들러.
    // pushKind에 따라 백엔드가 해당 분류 첨부만 골라 별도 채널톡 그룹으로 전송한다.
    // 재전송(prev push) 시 modal/sheet에서 change_note 입력 후 전송.
    // 서버 400(재전송 note 필수) 시 클라 상태 동기화 후 modal 1회 재시도(M1).
    async function erpRunChannelPush(btn, pushKind, resendRetryState) {
        const retryState = resendRetryState || { resendRecoveryUsed: false };

        // 푸시 본문은 저장 전 라이브 DOM에서 조립된다 — 미저장 변경이 있거나 아직
        // 승격되지 않은 draft 주문이면 "전송완료" 표시만 남고 DB엔 반영 안 되는 사고가 난다.
        // 그래서 되묻지 않고 여기서 먼저 저장(draft면 승격)한 뒤 푸시한다.
        // (저장 후 다시 들어와야 푸시되던 동선 제거 — 다른 PUSH 버튼과 동일 UX)
        // 재귀(resend note) 호출은 이미 저장을 마쳤으므로 다시 저장하지 않는다.
        if (!resendRetryState) {
            const _autosave = window.fomsErpAutosave;
            const _isDirty = !!(
                _autosave && typeof _autosave.isDirty === 'function' && _autosave.isDirty()
            );
            const _needsPersist =
                !(typeof ORDER_ID !== 'undefined' && ORDER_ID > 0) || erpIsDraftBackedOrder();
            if (_isDirty || _needsPersist) {
                erpSetStatus(
                    _isDirty
                        ? '저장되지 않은 변경이 있습니다. 저장 후 푸시합니다...'
                        : '푸시 전 주문을 저장합니다...'
                );
                // 필수값 검증(고객명·전화·주소·제품)은 그대로 통과해야 한다 —
                // 실패 시 저장 함수가 alert로 누락 항목을 알려주고 푸시는 중단된다.
                const saveResult = await erpSaveStructured({ redirect: false });
                if (saveResult?.success !== true) {
                    return;
                }
            }
        }

        // AS PUSH 본문은 서버가 저장된 주문으로 조립한다(SSOT) — AS 대시보드처럼 폼 DOM이
        // 없는 화면과 같은 문구를 보장하기 위해 여기서는 text를 만들지 않는다.
        let text = '';
        if (pushKind !== 'as') {
            if (typeof erpGenerateConversionText === 'function') {
                erpGenerateConversionText();
            }
            const rawConversionText = document.getElementById('erp-conversion-text')?.value || '';
            // 실측방(measure_room) PUSH 만 변환 텍스트를 그대로 보낸다 — 실측방은 실측일·
            // 시   간이 그대로 필요하다. 영발(measurement)·발주(drawing) 은 종전대로
            // 실측일/시간 헤더를 잘라낸다(영발방·발주방엔 실측 일정이 나가면 안 된다).
            text = pushKind === 'measure_room'
                ? String(rawConversionText).trim()
                : erpSliceConversionTextForChannelPush(rawConversionText);
            if (!text) {
                alert('변환할 내용이 없습니다. 주문 정보를 입력해주세요.');
                return;
            }
        }

        let orderId = (typeof ORDER_ID !== 'undefined' && ORDER_ID > 0) ? ORDER_ID : 0;
        if (!orderId || erpIsDraftBackedOrder()) {
            erpCanUsePersistedOrderAction('푸쉬는');
            return;
        }
        if (!orderId) {
            alert('주문 ID를 확보할 수 없습니다.');
            return;
        }

        // AS 는 미리 묻지 않는다 — 다시 보내기인지는 서버가 AS 건으로 정한다(새 AS 건의 첫 PUSH 는 이력이
        // 있어도 처음이다). 같은 건 다시 보내기면 전송 확인 창이 서버 답을 받아 바뀐 내용을 묻는다.
        let changeNote = retryState.changeNote || null;
        if (!changeNote && pushKind !== 'as' && typeof erpHasPriorChannelPush === 'function' && erpHasPriorChannelPush(pushKind)) {
            changeNote = await erpPromptChannelPushResendNote(pushKind);
            if (!changeNote) {
                return;
            }
        }

        const activeClass = btn.classList.contains('erp-push-btn--drawing') ? 'erp-push-btn--drawing'
            : btn.classList.contains('btn-warning') ? 'btn-warning'
            : btn.classList.contains('btn-primary') ? 'btn-primary'
            : btn.classList.contains('erp-push-btn--measure-room') ? 'erp-push-btn--measure-room'
            : btn.classList.contains('btn-info') ? 'btn-info'
            : btn.classList.contains('foms-btn--warning') ? 'foms-btn--warning'
            : btn.classList.contains('foms-btn--primary') ? 'foms-btn--primary'
            : btn.classList.contains('erp-mobile-push-btn--pastel') ? 'erp-mobile-push-btn--pastel'
            : btn.classList.contains('foms-btn--secondary') ? 'foms-btn--secondary'
            : null;
        const successClass = btn.classList.contains('foms-btn') ? 'foms-btn--success' : 'btn-success';

        btn.disabled = true;
        const originalHtml = btn.innerHTML;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 전송중...';

        const payload = { order_id: orderId, text, push_kind: pushKind };
        if (changeNote) {
            payload.change_note = changeNote;
        }

        if (pushKind === 'as') {
            if (typeof window.fomsConfirmAndSendAsPush !== 'function') {
                alert('AS 전송 확인창을 불러오지 못했습니다.');
                btn.innerHTML = originalHtml;
                btn.disabled = false;
                return;
            }
            try {
                const result = await window.fomsConfirmAndSendAsPush({
                    orderId: orderId,
                    changeNote: changeNote,
                });
                if (!result || result.cancelled) {
                    btn.innerHTML = originalHtml;
                    btn.disabled = false;
                    return;
                }
                if (result.success) {
                    erpFollowRecordVersion(orderId, result);
                    if (typeof erpMarkChannelPushSent === 'function') {
                        erpMarkChannelPushSent(pushKind, new Date().toISOString());
                    }
                    btn.innerHTML = '<i class="fas fa-check"></i> 전송완료';
                    if (activeClass) btn.classList.replace(activeClass, successClass);
                    setTimeout(() => {
                        btn.innerHTML = originalHtml;
                        if (activeClass) btn.classList.replace(successClass, activeClass);
                        btn.disabled = false;
                    }, 3000);
                    return;
                }
                alert(`채널톡 전송 실패:\n${result.error || result.message || '알 수 없는 오류'}`);
                btn.innerHTML = originalHtml;
                btn.disabled = false;
            } catch (e) {
                alert(`네트워크 오류: ${e.message}`);
                btn.innerHTML = originalHtml;
                btn.disabled = false;
            }
            return;
        }

        try {
            const resp = await fetch('/api/channel/push-manual', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();

            if (data.success) {
                erpFollowRecordVersion(orderId, data);
                if (typeof erpMarkChannelPushSent === 'function') {
                    erpMarkChannelPushSent(pushKind, new Date().toISOString());
                }
                btn.innerHTML = '<i class="fas fa-check"></i> 전송완료';
                if (activeClass) btn.classList.replace(activeClass, successClass);
                setTimeout(() => {
                    btn.innerHTML = originalHtml;
                    if (activeClass) btn.classList.replace(successClass, activeClass);
                    btn.disabled = false;
                }, 3000);
                return true;
            }

            const errMsg = data.error || data.message || '알 수 없는 오류';
            if (
                !retryState.resendRecoveryUsed
                && typeof erpIsChannelPushResendNoteRequired === 'function'
                && erpIsChannelPushResendNoteRequired(errMsg)
            ) {
                if (typeof erpMarkChannelPushSent === 'function') {
                    erpMarkChannelPushSent(pushKind);
                }
                btn.innerHTML = originalHtml;
                btn.disabled = false;
                const recoveryNote = await erpPromptChannelPushResendNote(pushKind);
                if (!recoveryNote) {
                    return;
                }
                return erpRunChannelPush(btn, pushKind, {
                    resendRecoveryUsed: true,
                    changeNote: recoveryNote,
                });
            }

            alert(`채널톡 전송 실패:\n${errMsg}`);
            btn.innerHTML = originalHtml;
            btn.disabled = false;
        } catch (e) {
            alert(`네트워크 오류: ${e.message}`);
            btn.innerHTML = originalHtml;
            btn.disabled = false;
        }
    }

    initErpMainDatePickers();

    loadMeasurementPanel();
    if (!window.__fomsErpMeasurementIntervalId) {
        // 30초 폴링은 **화면이 보일 때만** 돈다. 숨겨진 탭에서도 돌면 서버가 같은 실측
        // 창을 계속 다시 계산한다 — 열려 있는 탭 수만큼 곱해지는 비용이라 사용자는
        // 아무것도 못 느끼는 채로 서버만 먹는다(2026-09-01 실측: 호출당 서버 263ms).
        // 패널이 사라지면(프래그먼트 스왑) 타이머 자체를 접는다.
        window.__fomsErpMeasurementIntervalId = window.setInterval(function () {
            if (!document.getElementById('erp-order-measurement-panel')) {
                window.clearInterval(window.__fomsErpMeasurementIntervalId);
                window.__fomsErpMeasurementIntervalId = null;
                return;
            }
            if (document.visibilityState === 'hidden') return;
            loadMeasurementPanel();
        }, 30000);
    }
    if (!window.__FOMS_ERP_MEASUREMENT_VISIBILITY_BOUND) {
        // 돌아오는 즉시 1회 갱신 — 숨은 동안 건너뛴 만큼을 여기서 메운다(다음 틱까지
        // 최대 30초 낡은 값을 보여주지 않는다).
        window.__FOMS_ERP_MEASUREMENT_VISIBILITY_BOUND = true;
        document.addEventListener('visibilitychange', function () {
            if (document.visibilityState !== 'visible') return;
            if (!document.getElementById('erp-order-measurement-panel')) return;
            loadMeasurementPanel();
        });
    }

    // 서버 렌더에서 주입된 부트스트랩 페이로드를 1회 소비해 초기 페인트의 fetch 왕복을 제거한다.
    const erpBootstrap = _erpConsumeBootstrap();

    let _erpWillRunInitialLoad = false;
    if (ORDER_ID && ORDER_ID > 0) {
        const erpTabBtn = document.getElementById('erp-order-tab');
        const erpPane = document.getElementById('erp-order');
        const erpTabAlreadyActive =
            (erpTabBtn && erpTabBtn.classList.contains('active')) ||
            (erpPane && (erpPane.classList.contains('active') || erpPane.classList.contains('show')));
        if (erpTabAlreadyActive) {
            _erpWillRunInitialLoad = true;
            void (async () => {
                try {
                    window.clearTimeout(_erpReadyFailsafeId);
                    _erpMarkSurfaceReady();
                    await _erpYieldForFirstPaint();
                    await erpLoadStructured(erpBootstrap || undefined, { deferAttachments: true });
                    _erpLoadDeferredSurfaceDecorations();
                } finally {
                    window.clearTimeout(_erpReadyFailsafeId);
                    _erpMarkSurfaceReady();
                }
            })();
        }
    }
    if (!_erpWillRunInitialLoad) {
        // 초기 비동기 로드가 없는 경로(기능 OFF·미저장 신규·비활성 탭)는
        // 즉시 cloak을 해제한다. 해당 탭을 나중에 활성화할 때는 shown.bs.tab 핸들러에서
        // 첫 데이터 로드 완료 후 다시 ready를 설정해 네트워크 지연 동안의 flash를 가린다.
        window.clearTimeout(_erpReadyFailsafeId);
        _erpMarkSurfaceReady();
    }

    document.getElementById('erp-order-tab')?.addEventListener('shown.bs.tab', async function () {
        initErpMainDatePickers();
        loadMeasurementPanel();
        const fileInput = document.getElementById('erp-attachments-input');
        if (fileInput) {
            fileInput.value = '';
        }
        erpBindAttachmentPasteUpload();
        if (isErpOrderDraftMode() && (!ORDER_ID || ORDER_ID <= 0)) {
            const now = new Date();
            const localDateStr = [
                now.getFullYear(),
                String(now.getMonth() + 1).padStart(2, '0'),
                String(now.getDate()).padStart(2, '0')
            ].join('-');
            const localTimeStr = erpFormatHalfHourTime(now);

            const rd = document.getElementById('erp-received-date');
            const rt = document.getElementById('erp-received-time');
            if (rd) rd.value = localDateStr;
            if (rt) {
                rt.value = localTimeStr;
                erpSetReceivedTimeControlValue(localTimeStr);
            }
            const stageEl = document.getElementById('erp-workflow-stage');
            if (stageEl && !stageEl.value) stageEl.value = 'RECEIVED';
            syncWorkflowStageByOrderer();
        }
        if (ORDER_ID && ORDER_ID > 0) {
            // 미저장 편집이 있으면 서버 재조회로 DOM(사용자 입력)을 덮어쓰지 않는다.
            // 계산기/견적서 탭 왕복 시 타이핑이 stale 서버 데이터로 파괴되던 버그 차단.
            // dirty가 아닐 때만 서버 최신 상태를 재조회(타 팀 갱신 반영 유지).
            const _autosave = window.fomsErpAutosave;
            const _erpDirty = _autosave && typeof _autosave.isDirty === 'function'
                ? _autosave.isDirty() : false;
            if (!_erpDirty) {
                await erpLoadStructured();
                if (_autosave && typeof _autosave.recaptureBaseline === 'function') {
                    _autosave.recaptureBaseline();
                }
            }
            loadMeasurementPanel();
        }
    });
}
