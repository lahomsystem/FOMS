/** 주문서를 서버에 한 번 저장한다. */
import { erpOpenAsReceiveModal } from './as-receive';
import { erpCollectStructured } from './collect';
import { erpSetStatus } from './notice';
import {
  erpRequireOrderIdOrWarn,
  erpResolveCurrentOrderId,
  isErpOrderDraftMode,
  setErpOrderDraftMode,
} from './order-id';
import { erpGetPartnerLoadDate, erpGetRegionalConstructionType } from './orderer';
import { _paymentTogglePending } from './payment-toggle';
import {
  erpAppendFocusOrderParam,
  erpCarryLocalOnlyKeys,
  erpFocusWithoutScroll,
  erpIsNewOrderWizardUrl,
  erpLeaveTo,
  erpNavigateAfterStructuredSave,
} from './save';
import { erpConfirmConstructionWorkerOverwrite } from './workers';

export async function erpSaveStructuredOnce(opts = {}) {
    const doRedirect = opts.redirect !== false;
    const redirectUrlOverride = typeof opts.redirectUrl === 'string' ? opts.redirectUrl.trim() : '';

    // 필수 입력값 검증 (사용자 직접 저장 시에만 적용, 자동 저장 예외)
    if (opts._skipValidation !== true) {
        const missing = [];
        const nameVal = (document.getElementById('erp-customer-name')?.value || '').trim();
        const phoneVal = (document.getElementById('erp-customer-phone')?.value || '').trim();
        const addrVal = (document.getElementById('erp-address')?.value || '').trim();
        // 지방주문 체크 시 구분(하우드/협력사)은 서버가 400으로 강제하는 필수값 —
        // 여기서 안 잡으면 alert 없이 저장만 조용히 막힌다.
        const regionalChecked = document.getElementById('erp-regional-order')?.checked === true;
        const regionalTypeMissing = regionalChecked && !erpGetRegionalConstructionType();

        if (regionalTypeMissing) missing.push('지방주문 구분 (하우드/협력사)');
        if (!nameVal) missing.push('고객명');
        if (!phoneVal) missing.push('전화번호');
        if (!addrVal) missing.push('주소');

        // 제품 항목 중 품명이 1개 이상 있는지 확인
        const itemRows = document.querySelectorAll('#erp-items .erp-item-row');
        const hasProductName = Array.from(itemRows).some(row => {
            const nameInput = row.querySelector('[data-erp="product_name"]');
            return nameInput && nameInput.value.trim() !== '';
        });
        if (!hasProductName) missing.push('제품명 (최소 1개)');

        if (missing.length > 0) {
            // 래퍼가 먼저 찍은 '저장 중...'이 남지 않게 실패 사유로 교체
            erpSetStatus(`필수 항목 미입력: ${missing.join(', ')}`, true);
            alert(`다음 필수 항목을 입력해주세요:\n\n• ${missing.join('\n• ')}`);
            // 첫 번째 누락 필드에 포커스 (폼 상단 순서)
            if (regionalTypeMissing) erpFocusWithoutScroll(document.getElementById('erp-regional-construction-type'));
            else if (!nameVal) erpFocusWithoutScroll(document.getElementById('erp-customer-name'));
            else if (!phoneVal) erpFocusWithoutScroll(document.getElementById('erp-customer-phone'));
            else if (!addrVal) erpFocusWithoutScroll(document.getElementById('erp-address'));
            else {
                const firstItem = document.querySelector('#erp-items .erp-item-row [data-erp="product_name"]');
                erpFocusWithoutScroll(firstItem);
            }
            return { success: false, message: '필수 항목 미입력' };
        }
    }

    if (_paymentTogglePending) {
        await new Promise(resolve => {
            const deadline = Date.now() + 3000; // 최대 3초 대기
            const iv = setInterval(() => {
                if (!_paymentTogglePending || Date.now() >= deadline) {
                    clearInterval(iv);
                    resolve();
                }
            }, 50);
        });
    }

    // ORDER_ID 안전하게 확보
    let targetId = erpResolveCurrentOrderId();

    // 신규 주문(draft) 모드: ID가 0이면 반드시 draft 생성
    if (isErpOrderDraftMode() && targetId <= 0) {
        const id = await erpRequireOrderIdOrWarn('저장:');
        if (!id) return { success: false, message: '주문번호 생성 실패' };
        targetId = parseInt(String(id), 10) || 0;
    }

    if (targetId <= 0) {
        erpSetStatus('주문 ID를 찾을 수 없습니다.', true);
        return { success: false, message: '주문 ID를 찾을 수 없습니다.' };
    }

    if (!erpConfirmConstructionWorkerOverwrite()) {
        return { success: false, message: '시공 담당자 변경이 취소되었습니다.' };
    }

    erpSetStatus('저장 중...');
    // 저장 시작을 자동저장 모듈에 먼저 알린다. 저장(PUT)이 승격한 draft 를 뒤늦은
    // 자동저장(디바운스 타이머·beforeunload beacon)이 다시 draft 로 되돌려 주문이
    // 대시보드에서 사라지는 사고를 막는다(서버 행 잠금과 2중 방어).
    try { document.dispatchEvent(new Event('erp:order-saving')); } catch (_e) {}

    try {
        const structured_data = erpCollectStructured();
        const isRegionalOrder = document.getElementById('erp-regional-order')?.checked === true;
        const regionalConstructionType = isRegionalOrder ? erpGetRegionalConstructionType() : '';
        const partnerLoadDate = erpGetPartnerLoadDate();
        // _skipValidation(자동 저장) 경로 방어선 — 서버 400 왕복 전 차단.
        // 사용자 저장은 위 필수값 검증(alert)이 먼저 잡는다. 맨 .focus()는
        // 뷰포트를 폼 상단으로 튕겨 "저장 누르면 스크롤만 올라간다" 증상을 만들었다.
        if (isRegionalOrder && !regionalConstructionType) {
            erpSetStatus('지방주문 구분(하우드/협력사)을 선택해주세요.', true);
            erpFocusWithoutScroll(document.getElementById('erp-regional-construction-type'));
            return { success: false, message: '지방주문 구분을 선택해주세요.' };
        }

        // AS접수: 다른 단계 → AS접수로 "전환"한 직후에만 모달·저장 중단. 이미 서버에 AS접수면 일반 PUT 허용.
        const nextStage = (structured_data?.workflow?.stage || '').trim();
        const prevStage = (window.__erpLastStructuredData?.workflow?.stage || '').trim();
        const transitioningIntoAsReceived =
            nextStage === 'AS_RECEIVED' && prevStage !== 'AS_RECEIVED';
        if (transitioningIntoAsReceived) {
            const needServerSnapshot =
                !isErpOrderDraftMode() && targetId > 0;
            if (needServerSnapshot && !window.__erpStructuredLoadSucceeded) {
                erpSetStatus('먼저 주문 정보를 불러온 뒤 저장해주세요.', true);
                return { success: false, message: '주문 정보를 불러온 뒤 다시 시도해주세요.' };
            }
            // redirect: false(채널톡 자동 저장 등)에서도 모달을 띄워 저장 실패만 나오는 상황 방지
            erpOpenAsReceiveModal(targetId, prevStage);
            erpSetStatus('AS 접수 내용을 입력해주세요.');
            return { success: false, message: 'AS 접수 단계로 변경 시 내용 입력 후 접수를 완료해주세요.' };
        }

        const receivedDateEl = document.getElementById('erp-received-date');
        const receivedTimeEl = document.getElementById('erp-received-time');
        const received_date = receivedDateEl ? (receivedDateEl.value || '').trim() : '';
        const received_time = receivedTimeEl ? (receivedTimeEl.value || '').trim() : '';
        // 비고: 빈 문자열도 반드시 전송해야 한다. `notes: x || undefined`는 JSON.stringify 시 키가
        // 빠져 서버가 column을 갱신하지 않아(이전 값 유지) 삭제·변경이 반영되지 않는 버그가 난다.
        const notesVal = (document.getElementById('erp-notes')?.value ?? '').trim();

        // DATA-01 낙관 잠금: 로드/저장이 받은 mutation_version 을 If-Match 로 되돌려 보내
        // 동시 편집의 lost update(items 배열 통째 교체)를 서버에서 막는다.
        // opts.overwriteVersion 은 409·428 뒤 사용자가 "덮어쓰기"를 고른 재시도 → 서버의 최신 번호를 싣는다.
        const saveHeaders = { 'Content-Type': 'application/json' };
        const sendVersion = typeof opts.overwriteVersion === 'number'
            ? opts.overwriteVersion : window.__erpLastMutationVersion;
        if (typeof sendVersion === 'number') {
            saveHeaders['If-Match'] = String(sendVersion);
        }

        const res = await fetch(`/api/orders/${targetId}/structured`, {
            method: 'PUT',
            headers: saveHeaders,
            body: JSON.stringify({
                // DATA-01: provenance(raw_order_text/schema_version/confidence)는 전송하지 않는다.
                // 서버가 원본 파싱 provenance 를 보존한다(client overwrite 금지).
                structured_data,
                received_date: received_date || undefined,
                received_time: received_time || undefined,
                notes: notesVal,
                is_self_measurement: document.getElementById('erp-self-measurement')?.checked === true,
                is_regional: isRegionalOrder,
                construction_type: regionalConstructionType,
                // 협력사 지방주문만 싣는다(null → undefined 로 키가 빠져 서버 값 그대로).
                shipping_scheduled_date: partnerLoadDate ?? undefined
            })
        });
        const data = await res.json();
        // 409(VERSION_CONFLICT): 데이터 보존이 최우선 — 여기서 절대 erpLoadStructured()나
        // 폼 리셋을 호출하지 않는다(사용자가 입력한 내용이 화면에 그대로 남아야 한다).
        // 428(IF_MATCH_REQUIRED)도 같은 길: 최신 번호만 받아 와 묻고, 입력 칸은 건드리지 않는다.
        if (res.status === 409 || res.status === 428) {
            let latestVersion = data && data.current && data.current.mutation_version;
            if (typeof latestVersion !== 'number') {
                try {
                    const latestRes = await fetch(`/api/orders/${targetId}/structured`);
                    const latestData = await latestRes.json();
                    latestVersion = latestData && latestData.success ? latestData.mutation_version : null;
                } catch (_e) { latestVersion = null; }
            }
            if (typeof latestVersion !== 'number') {
                erpSetStatus('최신 주문 상태를 확인하지 못해 저장하지 않았습니다. 입력한 내용은 그대로 남아 있습니다.', true);
                return { success: false, message: '최신 주문 상태를 확인하지 못했습니다.' };
            }
            const wantsOverwrite = confirm(
                (res.status === 428
                    ? '다른 사용자가 이 주문을 먼저 수정했을 수 있습니다.\n'
                    : '다른 사용자가 이 주문을 먼저 수정했습니다.\n') +
                '내 입력으로 덮어쓸까요?\n\n' +
                '(취소하면 저장하지 않고 입력한 내용을 그대로 둡니다)\n' +
                '(도면·퀘스트·고객확인 정보는 서버가 지키므로 덮어써도 바뀌지 않습니다)'
            );
            if (!wantsOverwrite) {
                erpSetStatus('저장하지 않았습니다. 입력한 내용은 그대로 남아 있습니다.', true);
                return { success: false, declined: true, message: '다른 사용자의 수정과 충돌해 저장하지 않았습니다.' };
            }
            // 사용자가 고를 때만 다시 보낸다. 그사이 또 409 면 같은 물음이 한 번 더 뜬다.
            return await erpSaveStructuredOnce({ ...opts, overwriteVersion: latestVersion });
        }
        if (!data.success) {
            erpSetStatus(data.message || '저장 실패', true);
            return { success: false, message: data.message || '저장 실패' };
        }
        if (partnerLoadDate !== null) window.__erpShippingScheduledDate = partnerLoadDate;
        // 다음 저장이 stale 토큰으로 나가 무조건 409 가 되는 것을 막는다.
        window.__erpLastMutationVersion =
            typeof data.mutation_version === 'number' ? data.mutation_version : null;
        // 저장 성공 = 폼 단계가 서버 단계가 됨. 강제 변경 가드 base 를 함께 옮긴다.
        if (window.FOMS_STAGE_OVERRIDE &&
                typeof window.FOMS_STAGE_OVERRIDE.noteServerStage === 'function') {
            const _savedStageEl = document.getElementById('erp-workflow-stage');
            if (_savedStageEl) window.FOMS_STAGE_OVERRIDE.noteServerStage(_savedStageEl.value);
        }
        erpSetStatus(doRedirect ? '저장 완료! 이동합니다...' : '저장 완료');
        // 명시 저장(승격) 성공 → 자동저장 모듈이 로컬/세션 draft 흔적을 정리하도록 알림.
        try { document.dispatchEvent(new Event('erp:order-saved')); } catch (_e) {}
        // ORDER-REASON-00: 금액·일정·단계가 바뀐 저장이면 서버가 표시해서 보낸다. 판정은
        // 서버에만 있고, 화면은 저장이 끝난 뒤 사유를 받는다(저장을 막지 않는다).
        // **이동 전에 기다린다** — 저장 성공 직후 대시보드로 넘어가면 시트가 뜨자마자
        // 사라진다(2026-08-13 스테이징 QA 에서 실제로 그랬다).
        if (data.change_reason_required === true && data.change_set) {
            const reasonDetail = { orderId: targetId, changeSet: data.change_set, mode: 'full' };
            try {
                if (window.FomsChangeReason && typeof window.FomsChangeReason.prompt === 'function') {
                    await window.FomsChangeReason.prompt(reasonDetail);
                } else {
                    document.dispatchEvent(new CustomEvent('foms:change-reason-required', {
                        detail: reasonDetail
                    }));
                }
            } catch (_e) {}
        }
        // 저장 성공 후 Draft 모드 해제 → beforeunload 경고 비활성
        const wasDraftMode = isErpOrderDraftMode();
        if (wasDraftMode) {
            setErpOrderDraftMode(false);
        }
        if (structured_data && typeof structured_data === 'object') {
            if (!structured_data.meta || typeof structured_data.meta !== 'object') {
                structured_data.meta = {};
            }
            if (wasDraftMode || data.draft_cleared) {
                structured_data.meta.draft = false;
            }
            erpCarryLocalOnlyKeys(structured_data, window.__erpLastStructuredData);
            window.__erpLastStructuredData = structured_data;
        }
        if (typeof window.erpInvalidateEstimateCache === 'function') {
            window.erpInvalidateEstimateCache();
        }
        if (doRedirect) {
            if (redirectUrlOverride) {
                erpLeaveTo(redirectUrlOverride);
            } else if (isErpOrderDraftMode()) {
                erpLeaveTo(erpAppendFocusOrderParam('/erp/dashboard', targetId));
            } else {
                const referrerInput = document.querySelector('input[name="referrer"]');
                let targetUrl = referrerInput ? referrerInput.value : document.referrer;
                if (!targetUrl || targetUrl.includes(window.location.pathname)) targetUrl = '/erp/dashboard';
                // 방금 저장한 주문을 두고 "새 주문" 마법사(/add)로 돌려보내지 않는다 — 새 키로 빈 마법사가
                // 열려 빈 초안이 쌓였다(2026-10-26 설계서 docs/plans/2026-10-26-wizard-empty-draft-cleanup-spec.md D3).
                if (erpIsNewOrderWizardUrl(targetUrl)) targetUrl = '/erp/dashboard';
                erpNavigateAfterStructuredSave(erpAppendFocusOrderParam(targetUrl, targetId));
            }
        }
        return { success: true };
    } catch (e) {
        console.error(e);
        erpSetStatus(`저장 실패: ${String(e?.message || e)}`, true);
        return { success: false, message: String(e?.message || e) };
    }
}
