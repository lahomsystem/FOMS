/** AS 접수 창의 값을 확인하고 보낸다. */
import { erpRenderAsReceiveFilePreview } from './as-receive-files';
import { erpAsReceiveWorkerNames, erpAsReceiveWorkersKept } from './as-receive-workers';
import { erpAsReceiveCanReseedBilling, erpOpenAsReceiveModal } from './as-receive';
import { erpShowLatestAfterAsRegister } from './load';
import { erpNotifyAsReceiveResult, erpSetStatus } from './notice';
import { erpResolveCurrentOrderId } from './order-id';
import { erpApplyAsStageDisplay } from './orderer';
import { erpFocusWithoutScroll, erpSaveStructured } from './save';
import { erpApplyAsOwnersAfterRegister, erpApplyAsRegisterWorkers } from './workers';

// AS 접수 모달: 파일 미리보기, 10MB 경고, 제출, 취소 시 롤백
export function initAsReceiveModal() {
    const modalEl = document.getElementById('asReceiveModal');
    const contentEl = document.getElementById('as-receive-content');
    const filesEl = document.getElementById('as-receive-files');
    const previewEl = document.getElementById('as-receive-preview');
    const submitBtn = document.getElementById('as-receive-submit-btn');
    const amountWrap = document.getElementById('as-receive-amount-wrap');
    const amountEl = document.getElementById('as-receive-amount');
    const sinceBadge = document.getElementById('as-receive-since-badge');
    const lockedNote = document.getElementById('as-receive-billing-locked-note');
    const billingRadios = () => Array.from(document.querySelectorAll('input[name="as-receive-billing"]'));

    function selectedBillingType() {
        const checked = billingRadios().find((r) => r.checked);
        return checked ? checked.value : 'free';
    }

    function syncBillingUi() {
        if (amountWrap) amountWrap.classList.toggle('d-none', selectedBillingType() !== 'paid');
    }
    billingRadios().forEach((r) => r.addEventListener('change', syncBillingUi));

    // 모바일 v2 코호트 페이지(edit_order_body.html)는 PC·모바일 파티얼을 모두 렌더한 뒤
    // 인라인 스크립트로 한쪽을 remove 한다. 두 벌의 라디오는 <form> 조상이 없어 같은
    // name이 문서 전체로 스코프되고, 파싱 중 두 번째 checked가 첫 번째의 checkedness를
    // 지운다 → 데스크톱에서 모바일 블록이 제거되면 남은 PC 세그먼트가 "선택 0개"가 된다
    // (defaultChecked:true / checked:false). 저장값은 selectedBillingType()의 'free'
    // 폴백으로 정확하지만 화면에는 기본값이 안 보인다. 그래서 살아남은 쪽을 보정한다.
    // 템플릿의 checked 속성을 지우는 방식은 반대 코호트에서 같은 버그를 만든다.
    function ensureBillingSelection() {
        const radios = billingRadios();
        if (!radios.length || radios.some((r) => r.checked)) return;
        (radios.find((r) => r.value === 'free') || radios[0]).checked = true;
    }
    ensureBillingSelection();

    // 재접수(지방 재상차 등)는 서버가 billing 페이로드를 무시하고 기존 판정을 보존한다
    // (foms/api/cs/as_orders.py: as_billing이 dict면 시드 건너뜀). 그래서 세그먼트를
    // 열어두면 "골랐는데 저장 안 됨"이 된다 — 기존값으로 고정하고 잠근다.
    // 예외 = 완료 뒤 **새 건**(reintake): 지난 건 판정이 cycle.billing_snapshot 에
    // 봉인돼 있어 서버가 이번 선택으로 재시드한다. 그때만 잠금을 푼다
    // (erpAsReceiveCanReseedBilling 이 서버 조건과 같은 술어를 쓴다).
    function applyExistingBillingLock() {
        const existing = window.__erpLastStructuredData?.shipment?.as_billing;
        const locked = !!existing && typeof existing === 'object' && !Array.isArray(existing)
            && !erpAsReceiveCanReseedBilling();
        const radios = billingRadios();
        if (locked) {
            const type = String(existing.type || 'free');
            radios.forEach((r) => { r.checked = (r.value === type); r.disabled = true; });
            if (amountEl) {
                amountEl.value = (existing.amount === null || existing.amount === undefined)
                    ? ''
                    : String(existing.amount);
                amountEl.disabled = true;
            }
        } else {
            radios.forEach((r) => { r.disabled = false; });
            if (amountEl) amountEl.disabled = false;
        }
        if (lockedNote) lockedNote.classList.toggle('d-none', !locked);
    }

    function refreshSinceBadge() {
        if (!sinceBadge) return;
        // 시공일(#erp-construction-date)은 "2026-03-13, 2026-03-14"처럼 여러 날짜가
        // 들어가는 text input이라 new Date(raw) 직접 파싱은 NaN이 난다. ISO 문자열은
        // 사전순=시간순이므로 정렬 후 마지막(가장 늦은 시공일)을 기준으로 잡는다.
        const raw = (document.getElementById('erp-construction-date')?.value || '').trim();
        const found = raw.match(/\d{4}-\d{2}-\d{2}/g);
        if (!found || !found.length) { sinceBadge.classList.add('d-none'); return; }
        const base = new Date(`${found.slice().sort().pop()}T00:00:00`);
        if (Number.isNaN(base.getTime())) { sinceBadge.classList.add('d-none'); return; }
        const months = Math.max(0, Math.floor((Date.now() - base.getTime()) / (1000 * 60 * 60 * 24 * 30.44)));
        sinceBadge.textContent = `시공 후 ${months}개월 경과`;
        sinceBadge.classList.remove('d-none');
    }

    if (filesEl && previewEl) {
        filesEl.addEventListener('change', function () {
            window.__erpAsReceiveClipboardFiles = [];
            const files = Array.from(this.files || []);
            erpRenderAsReceiveFilePreview(files);
        });
    }

    // 새 건은 빈 칸으로 연다(D4). 지난 증상은 버튼을 누른 사람만 가져가고,
    // '지우기'로 언제든 빈 칸으로 되돌린다 — 실수로 지난 내용이 남는 걸 막는다.
    const loadPrevBtn = document.getElementById('as-receive-load-prev');
    const clearContentBtn = document.getElementById('as-receive-clear-content');
    const loadHint = document.getElementById('as-receive-load-hint');
    if (loadPrevBtn && contentEl) {
        loadPrevBtn.addEventListener('click', function () {
            contentEl.value = (window.__erpLastStructuredData?.shipment?.as_content || '').trim();
            if (clearContentBtn) clearContentBtn.classList.remove('d-none');
            if (loadHint) loadHint.classList.remove('d-none');
            erpFocusWithoutScroll(contentEl);
        });
    }
    if (clearContentBtn && contentEl) {
        clearContentBtn.addEventListener('click', function () {
            contentEl.value = '';
            clearContentBtn.classList.add('d-none');
            if (loadHint) loadHint.classList.add('d-none');
            erpFocusWithoutScroll(contentEl);
        });
    }

    // AS-INTAKE-01: ERP 주문 화면의 **첫 AS 접수** 입구.
    //
    // 원래 입구는 본공정 드롭다운의 'AS접수' 옵션이었고, 저장 시 nextStage ==='AS_RECEIVED'
    // 를 보고 이 모달을 열었다(위 transitioningIntoAsReceived). 2026-09-04 `308366961` 이
    // 그 옵션을 지웠다 — 값을 실제로 쓰면 workflow.stage 가 덮여 도면·생산·시공 큐에서
    // 주문이 영구 이탈했기 때문이다(운영 실측 62건). 옳은 판단이었지만 **그 옵션에만
    // 의존하던 트리거가 남아** 첫 AS 접수 경로가 통째로 사라졌다(시공 화면·AS 대시보드
    // 재접수만 남았다). 그래서 stage 를 건드리지 않는 버튼으로 같은 모달을 연다.
    document.querySelectorAll('[data-erp-as-receive-open]').forEach(function (button) {
        if (button.dataset.erpAsReceiveBound === '1') return;
        button.dataset.erpAsReceiveBound = '1';
        button.addEventListener('click', function () {
            if (!window.__erpStructuredLoadSucceeded) {
                alert('주문 정보를 불러온 뒤 다시 시도해주세요.');
                return;
            }
            const targetId = parseInt(button.dataset.orderId || '', 10)
                || erpResolveCurrentOrderId();
            // 현재 본공정을 그대로 넘긴다 — 모달은 AS 종료 후 이 값으로 되돌린다.
            const previousStage =
                (window.__erpLastStructuredData?.workflow?.stage || '').trim();
            if (!erpOpenAsReceiveModal(targetId, previousStage)) {
                alert('AS 접수 화면을 열 수 없습니다.');
                return;
            }
            erpSetStatus('AS 접수 내용을 입력해주세요.');
        });
    });

    document.querySelectorAll('[data-erp-as-reregister-open]').forEach(function (button) {
        if (button.dataset.erpAsReregisterBound === '1') return;
        button.dataset.erpAsReregisterBound = '1';
        button.addEventListener('click', function () {
            if (!window.__erpStructuredLoadSucceeded) {
                alert('주문 정보를 불러온 뒤 다시 시도해주세요.');
                return;
            }
            const targetId = parseInt(button.dataset.orderId || '', 10)
                || erpResolveCurrentOrderId();
            const previousStage =
                (window.__erpLastStructuredData?.workflow?.stage || '').trim();
            if (!erpOpenAsReceiveModal(targetId, previousStage, { reregister: true })) {
                alert('AS 접수 수정 화면을 열 수 없습니다.');
                return;
            }
            erpSetStatus('수정할 AS 접수 내용을 확인해주세요.');
        });
    });

    if (modalEl) {
        // 오픈마다 재평가(상차일 wrap과 동일 원칙): 판정 잠금 → 세그먼트 → 경과 배지 순.
        modalEl.addEventListener('shown.bs.modal', function () {
            applyExistingBillingLock();
            syncBillingUi();
            refreshSinceBadge();
        });
        modalEl.addEventListener('hidden.bs.modal', function () {
            if (window.__erpAsReceiveSubmitted !== true) {
                const stageEl = document.getElementById('erp-workflow-stage');
                const prev = (window.__erpAsReceivePreviousStage || '').trim();
                if (stageEl && prev) stageEl.value = prev;
            }
            window.__erpAsReceiveSubmitted = false;
        });
    }

    if (submitBtn) {
        submitBtn.addEventListener('click', async function () {
            const content = (contentEl?.value || '').trim();
            if (!content) {
                alert('AS 내용을 입력해주세요.');
                erpFocusWithoutScroll(contentEl);
                return;
            }
            const targetId = window.__erpAsReceiveTargetId;
            if (!targetId || targetId <= 0) {
                alert('주문 ID를 찾을 수 없습니다.');
                return;
            }
            submitBtn.disabled = true;
            // 시공일이 지났는데 시공 단계인 주문이면 시공 완료도 같이 할지 먼저 묻는다(창을 닫으면 접수도 멈춘다).
            const finishAnswer = window.FomsAsFinishAsk
                ? await window.FomsAsFinishAsk.ask(targetId, modalEl) : 'no';
            if (finishAnswer === 'cancel') {
                submitBtn.disabled = false;
                return;
            }
            const origHtml = submitBtn.innerHTML;
            submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status"></span> 처리 중...';

            // 지방주문 + 상차일 입력 시 AS 등록 payload에 포함(정본 경로에서 원자적 저장).
            const regPayload = { as_content: content };
            if (finishAnswer === 'yes') regPayload.finish_construction = true;
            // 최초 접수의 무상/유상 "추정". 확정·전환은 POST /as/billing 소관이며,
            // 재접수 시에는 서버가 이 두 필드를 무시하고 기존 판정을 보존한다.
            const billingType = selectedBillingType();
            regPayload.billing_type = billingType;
            if (billingType === 'paid') {
                const amt = parseInt(amountEl?.value || '', 10);
                if (!Number.isNaN(amt) && amt >= 0) regPayload.amount = amt;
            }
            // 재발 표식은 새 건 core 에만 붙는다 — 열린 건 재접수(같은 건 갱신)에서는
            // 체크박스 자체가 숨겨져 있고 서버도 recurrence 를 봉인하지 않는다.
            const recurEl = document.getElementById('as-receive-recurrence');
            if (recurEl && recurEl.checked && window.__erpAsReceiveMode === 'reintake') {
                regPayload.recurrence = true;
            }
            // 시공 잘못 표시도 새 건 core 에만 붙는다(서버가 열린 건 재접수에는 쓰지 않는다).
            const faultEl = document.getElementById('as-receive-installer-fault');
            if (faultEl && faultEl.checked && window.__erpAsReceiveMode !== 'edit') {
                regPayload.installer_fault = true;
            }
            // 완료 주문 AS 도면 흐름 1: 접수와 같은 저장에서 도면팀에 부탁한다(서버가 같은 mutation 에서 차수를 연다).
            const drawingReqEl = document.getElementById('as-receive-drawing-request');
            if (drawingReqEl && drawingReqEl.checked && !drawingReqEl.disabled) {
                const drawingMemoEl = document.getElementById('as-receive-drawing-memo');
                regPayload.drawing_request = { memo: (drawingMemoEl?.value || '').trim() };
            }
            const asWorkerNames = (window.__erpAsReceiveMode === 'edit' || erpAsReceiveWorkersKept())
                ? [] : erpAsReceiveWorkerNames();
            if (asWorkerNames.length) regPayload.as_worker_names = asWorkerNames;
            const shipDateEl = document.getElementById('as-receive-shipping-date');
            const isRegionalNow = document.getElementById('erp-regional-order')?.checked === true;
            const shipDateVal = (shipDateEl?.value || '').trim();
            if (isRegionalNow && shipDateVal) {
                regPayload.shipping_scheduled_date = shipDateVal;
            }

            try {
                const regRes = await fetch(`/api/orders/${targetId}/as/register`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(regPayload)
                });
                const regData = await regRes.json();
                if (!regData.success) {
                    throw new Error(regData.message || 'AS 접수 등록 실패');
                }
                if (typeof regData.mutation_version === 'number'
                        && regData.base_mutation_version === window.__erpLastMutationVersion) {
                    // 접수 바로 앞 번호가 이 화면이 본 번호다 — 접수가 올린 번호를 이어받는다. 다르면 옛 번호를 그대로 둔다.
                    // 그러면 아래에서 고치던 내용을 저장할 때 서버가 덮어쓸지 묻는다(409).
                    window.__erpLastMutationVersion = regData.mutation_version;
                }
                const autosave = window.fomsErpAutosave; // 스크립트를 못 받은 화면에는 없다 — 그때는 고치던 것이 있다고 본다
                const nothingEdited = !!autosave && !autosave.hasUnsavedEdits();
                // 접수는 시공자 칸을 비운다(AS 는 원래 시공자가 갈 수도, 다른 시공자 · AS 기사가 갈 수도 있다 — 설계서
                // 2026-11-23-as-worker-blank-and-as-technicians). 서버가 돌려준 값으로 화면 칸과 기억해 둔 값을 맞춘다 —
                // 안 맞추면 바로 아래 저장(erpSaveStructured)이 화면에 남은 옛 시공자를 다시 써 넣는다(2026-11-24 운영 제보).
                // 접수가 함께 바꾼 상차일 · 단계 · 접수 내용도 같은 까닭으로 맞춘다.
                erpApplyAsRegisterWorkers(regData.construction_workers);
                erpApplyAsOwnersAfterRegister(regData);
                const asWorkerEl = document.getElementById('as-receive-worker-names');
                if (asWorkerEl) asWorkerEl.value = '';
                if (isRegionalNow && shipDateVal) {
                    window.__erpShippingScheduledDate = shipDateVal;
                    const loadDateEl = document.getElementById('erp-partner-load-date');
                    if (loadDateEl) loadDateEl.value = shipDateVal;
                }
                if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
                    window.__erpLastStructuredData = {};
                }
                if (!window.__erpLastStructuredData.workflow || typeof window.__erpLastStructuredData.workflow !== 'object') {
                    window.__erpLastStructuredData.workflow = {};
                }
                const stageInput = document.getElementById('erp-workflow-stage');
                if (regData.main_flow_closed === true) {
                    // 서버가 시공 완료로 닫았다 — 화면이 든 옛 단계(시공)도 맞춘다.
                    window.__erpLastStructuredData.workflow.stage = 'COMPLETED';
                    window.__erpAsReceivePreviousStage = 'COMPLETED';
                    if (stageInput) stageInput.value = 'COMPLETED';
                    window.FOMS_STAGE_OVERRIDE?.noteServerStage?.('COMPLETED');
                }
                if (!window.__erpLastStructuredData.shipment || typeof window.__erpLastStructuredData.shipment !== 'object') {
                    window.__erpLastStructuredData.shipment = {};
                }
                window.__erpLastStructuredData.shipment.as_content = content;
                // 접수가 바꾼 칸은 사람이 고친 것이 아니다 — 여기까지를 자동 저장의 새 기준으로 삼는다.
                if (nothingEdited) autosave.recaptureBaseline();

                const previewCtl = document.getElementById('as-receive-preview')
                    && document.getElementById('as-receive-preview')._asOrder;
                const fallbackFiles = Array.isArray(window.__erpAsReceiveClipboardFiles)
                    ? window.__erpAsReceiveClipboardFiles
                    : [];
                const nativeFiles = filesEl?.files ? Array.from(filesEl.files) : [];
                const files = previewCtl
                    ? previewCtl.getFiles()
                    : (fallbackFiles.length ? fallbackFiles : nativeFiles);
                // AS-FRESH-01: 접수 첨부를 접수 기록에 결합한다. 무편집 재접수는 서버가
                // 직전 동일 본문 항목 id 를 돌려주므로 그 파일도 고아가 되지 않는다.
                const receptionLogId = regData.reception_log_id || '';
                const receiveAsKind = typeof window.fomsAsKindValue === 'function'
                    ? window.fomsAsKindValue('as-receive-preview') : '';
                if (files.length > 0) {
                    if (typeof window.fomsUploadOrderAttachmentsBatch === 'function') {
                        await window.fomsUploadOrderAttachmentsBatch({
                            orderId: targetId,
                            files: files,
                            folder: `orders/${targetId}/attachments`,
                            category: 'as',
                            asLogId: receptionLogId || null,
                            asKind: receiveAsKind,
                            sortOrders: files.map(function (_file, index) { return index; }),
                            useDirectUpload: (typeof USE_DIRECT_UPLOAD !== 'undefined' && USE_DIRECT_UPLOAD),
                            onPrepareProgress: function (info) {
                                erpSetStatus(`이미지 최적화 중... (${info.done}/${info.total})`);
                            },
                            onUploadProgress: function (info) {
                                erpSetStatus(`AS 첨부 업로드 중... (${Math.round(info.done)}/${info.total})`);
                            }
                        });
                    } else {
                        let uploaded = 0;
                        for (let i = 0; i < files.length; i += 1) {
                            let upFile = files[i];  // 공용 올리기가 없을 때도 사진은 줄여 올린다(긴 변 1920px · 큰 PNG 는 JPG)
                            if (typeof window.compressImageFile === 'function') {
                                try { upFile = await window.compressImageFile(files[i], { quality: 0.8, pngToJpeg: receiveAsKind !== 'drawing' }); } catch (_) { upFile = files[i]; }
                            }
                            const fd = new FormData();
                            fd.append('file', upFile);
                            fd.append('category', 'as');
                            if (receiveAsKind === 'drawing') fd.append('as_kind', 'drawing');
                            if (receptionLogId) fd.append('as_log_id', receptionLogId);
                            fd.append('sort_order', String(i));
                            const res = await fetch(`/api/orders/${targetId}/attachments`, { method: 'POST', body: fd });
                            const data = await res.json();
                            if (data && data.success) uploaded += 1;
                            erpSetStatus(`AS 첨부 업로드 중... (${uploaded}/${files.length})`);
                        }
                        if (uploaded !== files.length) {
                            throw new Error('일부 AS 첨부 업로드에 실패했습니다.');
                        }
                    }
                }

                window.__erpAsReceiveSubmitted = true;
                window.__erpAsReceiveDraftKey = '';
                if (window.fomsAsReceiveDraft) window.fomsAsReceiveDraft.clear(targetId);
                // workflow.stage 는 건드리지 않고 표시만 바꾼다 - AS 축은 본공정 stage 와
                // 직교하고(STATE-AS-01), 서버 _pin_form_stage_to_server 가 폐기한다.
                if (stageInput) stageInput.dataset.erpAsActive = '1'; // 최신 내용을 다시 읽어 채워도 AS 표시가 남는다
                erpApplyAsStageDisplay(true);

                bootstrap.Modal.getInstance(modalEl)?.hide();
                erpSetStatus('AS 접수 저장 중...');

                // 2026-09-21 사용자 결정: 접수 뒤 AS 탭으로 나가지 않는다. 접수 직후
                // 이 화면에서 AS 푸시(알림톡·PUSH)를 이어서 하므로, 저장만 하고
                // 'AS 등록 완료' 를 띄운 채 ERP Order 에 머문다. 저장 실패도 화면을
                // 떠나지 않고 상태줄로 말한다(자동 이동은 실패를 삼켰다).
                // 상태줄 글자만 바뀌면 됐는지 안 됐는지 모른다(2026-09-23 사용자 제보) —
                // 결과를 눈에 띄는 알림으로도 띄운다.
                let failMsg = '';
                if (autosave && !autosave.hasUnsavedEdits()) {
                    await erpShowLatestAfterAsRegister(targetId); // 고치던 것이 없으니 저장할 것도 없다
                } else {
                    const saveResult = await erpSaveStructured({ redirect: false });
                    if (!saveResult || saveResult.success !== true) {
                        failMsg = saveResult && saveResult.declined
                            ? 'AS 접수는 됐습니다. 고치던 내용은 아직 저장하지 않았고 화면에 그대로 있습니다.'
                            : 'AS 접수는 등록됐지만 주문 저장에 실패했습니다. 저장을 다시 눌러 주세요.';
                    }
                }
                if (!failMsg) {
                    erpSetStatus('AS 등록 완료');
                    // 흐름 1: 도면팀 부탁 결과를 같은 알림에 붙인다(서버 응답 as_drawing).
                    const drawingNote = regData.as_drawing === 'opened'
                        ? ' · 도면팀에 AS 도면을 부탁했어요'
                        : (regData.as_drawing === 'already_open' ? ' · 도면팀이 이미 AS 도면을 그리고 있어요' : '');
                    const finishNote = window.FomsAsFinishAsk
                        ? window.FomsAsFinishAsk.resultNote(finishAnswer, regData) : '';
                    erpNotifyAsReceiveResult('AS 접수 완료' + finishNote + drawingNote);
                } else {
                    erpSetStatus(failMsg, true);
                    alert(failMsg);
                }
            } catch (e) {
                console.error(e);
                alert(e?.message || 'AS 접수 처리 중 오류가 발생했습니다.');
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = origHtml;
            }
        });
    }
}
