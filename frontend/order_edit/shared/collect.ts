/** 주문서의 값을 저장할 꼴로 모은다. */
import { erpBuildFreeInputStoredValue } from './amount-text';
import { erpBuildTotals, erpCoerceAmount, erpParseFreeInputAmount } from './amounts';
import { erpNormalizeConstructionWorkers } from './names';
import { getOrdererValue } from './orderer';
import { _erpNormalizePaymentData } from './payment-marks';
import { _erpBoolConfirmed } from './words';

/**
 * 이 폼에 칸이 없는 최상위 키. 저장(PUT /structured)은 본문 전체로 JSONB 를 바꿔 끼우므로 화면 사본의 값을 그대로 되실어
 * 보낸다(AS as_content 등). 사람이 이 폼에서 고친 것이 아니라서, 자동 저장은 '고친 것이 있나'를 볼 때 이 키를 뺀다
 * (erp-order-autosave.js editedParts).
 * 도면 축·퀘스트·고객확인(blueprint)은 싣지 않는다 — 서버가 폼 값과 무관하게 저장 순간의 서버값으로 고정한다
 * (structured_form_projection.lock_server_owned_keys). 화면 사본에는 ERP_LOCAL_ONLY_TRACE_KEYS 로 옮겨 담는다.
 */
export const ERP_PRESERVED_TOP_LEVEL_KEYS = [
    'shipment',
    'assignments',
    'meta',
    'estimate_preview',
    'channeltalk_push',
    'channeltalk_push_drawing',
    'channeltalk_push_estimate',
    'channeltalk_push_as',
    'channeltalk_push_measure_room',
];

export function erpCollectStructured() {
    const itemsWrap = document.getElementById('erp-items');
    const items = [];
    let itemsTotal = 0;
    itemsWrap.querySelectorAll('.erp-item-row').forEach(row => {
        const obj = {};
        // ORDER-ITEM-UID: 렌더 때 실어둔 식별자를 그대로 돌려보낸다(서버가 이 값의 진위를
        // 검증한다 — 이 주문에 없던 uid 는 서버가 버리고 새로 발급한다).
        if (row.dataset.itemUid) obj.uid = row.dataset.itemUid;
        row.querySelectorAll('[data-erp]').forEach(inp => {
            if (inp.closest('.erp-spec-row')) return;
            obj[inp.dataset.erp] = inp.type === 'checkbox' ? !!inp.checked : inp.value;
        });
        // 규격 다중 행 수집
        const specRows = [];
        row.querySelectorAll('.erp-spec-row').forEach(sr => {
            const w = String(sr.querySelector('[data-erp="spec_width"]')?.value ?? '').trim();
            const d = String(sr.querySelector('[data-erp="spec_depth"]')?.value ?? '').trim();
            const h = String(sr.querySelector('[data-erp="spec_height"]')?.value ?? '').trim();
            if (w || d || h) {
                specRows.push({ spec_width: w, spec_depth: d, spec_height: h });
            }
        });
        const rawSpecEl = row.querySelector('[data-erp="spec"]');
        const rawSpec = String(obj.spec || '').trim();
        const rawSpecWasDerived = rawSpecEl?.dataset?.erpSpecDerived === '1';
        if (specRows.length > 0) {
            obj.spec_rows = specRows;
            const first = specRows[0];
            obj.spec_width = first.spec_width;
            obj.spec_depth = first.spec_depth;
            obj.spec_height = first.spec_height;
            const specLines = specRows.map(function (sr) {
                return [sr.spec_width, sr.spec_depth, sr.spec_height].filter(Boolean).join('x');
            }).filter(Boolean);
            obj.spec = rawSpec && !rawSpecWasDerived ? rawSpec : (specLines.join(', ') || rawSpec);
        } else {
            obj.spec_rows = [];
            obj.spec_width = '';
            obj.spec_depth = '';
            obj.spec_height = '';
            obj.spec = rawSpec;
        }
        if (obj.price) {
            const digits = String(obj.price).replace(/[^0-9]/g, '');
            obj.price = digits ? parseInt(digits, 10) : obj.price;
            if (typeof obj.price === 'number' && Number.isFinite(obj.price)) {
                itemsTotal += obj.price;
            }
        }
        // 현장 스펙 즉시견적(플래그 게이트): 계산 활성 항목의 pricing 스냅샷 첨부. off면 no-op.
        if (window.ERP_SPEC_PICKER_ENABLED && window.ErpSpecCalc) {
            try { window.ErpSpecCalc.collectPricing(row, obj); } catch (e) { console.warn('[erp-spec-calc] collect 실패', e); }
        }
        items.push(obj);
    });

    // 안전하게 값 가져오는 헬퍼 함수
    const getVal = (id) => {
        const el = document.getElementById(id);
        return el ? (el.value || '') : '';
    };

    const getCheck = (id) => {
        const el = document.getElementById(id);
        return el ? !!el.checked : false;
    };
    const depositAmount = erpCoerceAmount(getVal('erp-deposit-amount'));
    const discountAmount = erpCoerceAmount(getVal('erp-discount-amount'));
    const freeInputAmount = erpParseFreeInputAmount();
    const totals = erpBuildTotals(itemsTotal, depositAmount, discountAmount, freeInputAmount);

    const prevSd = (window.__erpLastStructuredData && typeof window.__erpLastStructuredData === 'object')
        ? window.__erpLastStructuredData
        : {};

    // DATA-01: provenance(schema_version/confidence)는 서버 소유다. 폼은 전송하지 않는다
    // (서버가 old-wins 로 보존). totals 도 서버가 재계산하지만, 편집 폼 표시용으로만 담는다.
    const structured = {
        entity_type: 'order_structured',
        totals,
        parties: {
            customer: {
                name: getVal('erp-customer-name'),
                phone: getVal('erp-customer-phone')
            },
            orderer: { name: typeof getOrdererValue === 'function' ? getOrdererValue() : getVal('erp-orderer') },
            manager: (function () {
                // MULTI-MGR-01: 뱃지 여러 개 — 첫 뱃지가 대표(name), 전체는 names.
                const names = erpNormalizeConstructionWorkers(getVal('erp-manager'));
                return { name: names[0] || '', names: names };
            })()
        },
        site: (function () {
            const full = getVal('erp-address').trim();
            return { address_main: full, address_detail: '', address_full: full };
        })(),
        schedule: {
            measurement: (function () {
                const timeSelect = document.getElementById('erp-measurement-time-select');
                const timeInput = document.getElementById('erp-measurement-time');
                let timeValue = '';
                if (timeSelect) {
                    if (timeSelect.value === '__direct__') {
                        timeValue = timeInput ? timeInput.value : '';
                    } else {
                        timeValue = timeSelect ? timeSelect.value : '';
                    }
                }
                return { date: getVal('erp-measurement-date'), time: timeValue };
            })(),
            construction: (function () {
                const timeSelect = document.getElementById('erp-construction-time-select');
                const timeInput = document.getElementById('erp-construction-time');
                let timeValue = '';
                if (timeSelect) {
                    if (timeSelect.value === '__direct__') {
                        timeValue = timeInput ? timeInput.value : '';
                    } else {
                        timeValue = timeSelect.value;
                    }
                }
                return { raw: '', date: getVal('erp-construction-date'), time: timeValue };
            })()
        },
        notes: {
            phone_note: getVal('erp-phone-note'),
            address_note: getVal('erp-address-note'),
            measurement_note: getVal('erp-measurement-note'),
            construction_note: getVal('erp-construction-note')
        },
        workflow: (function () {
            const prevWorkflow = (prevSd.workflow && typeof prevSd.workflow === 'object' && !Array.isArray(prevSd.workflow))
                ? prevSd.workflow
                : {};
            let workflow = {};
            try {
                workflow = JSON.parse(JSON.stringify(prevWorkflow));
            } catch (e) {
                workflow = Object.assign({}, prevWorkflow);
            }
            // 폼 hidden stage 가 서버보다 뒤처진 값이면 역행(도면→실측) 사고. 앞선 단계 유지.
            const formStage = getVal('erp-workflow-stage');
            const prevStage = String(prevWorkflow.stage || '').trim();
            const rank = {
                RECEIVED: 0, '주문접수': 0,
                MEASURE: 1, '실측': 1,
                DRAWING: 2, '도면': 2,
                CONFIRM: 3, '고객컨펌': 3,
                PRODUCTION: 4, '생산': 4,
                CONSTRUCTION: 5, '시공': 5,
                CS: 6, COMPLETED: 7, '완료': 7
            };
            const formRank = Object.prototype.hasOwnProperty.call(rank, formStage) ? rank[formStage] : -1;
            const prevRank = Object.prototype.hasOwnProperty.call(rank, prevStage) ? rank[prevStage] : -1;
            // 알려진 단계끼리: 인접 전진(+1)만 허용. 역행·스킵은 서버 단계 유지(override API).
            if (formRank >= 0 && prevRank >= 0) {
                if (formRank === prevRank + 1 || formStage === prevStage) {
                    workflow.stage = formStage || prevStage;
                } else {
                    workflow.stage = prevStage;
                }
            } else {
                workflow.stage = formStage || prevStage;
            }
            return workflow;
        })(),
        flags: {
            urgent: getCheck('erp-urgent-flag'),
            urgent_reason: getVal('erp-urgent-reason'),
            factory2: getCheck('erp-factory2'),
            // 해피콜 상태(부재·콜백). 비고(Order.notes)와 따로 둬야 실측 화면에 안 섞인다.
            happy_call: getVal('erp-happy-call')
        },
        payment: (function () {
            const prev = window.__erpLastStructuredData ? _erpNormalizePaymentData(window.__erpLastStructuredData) : _erpNormalizePaymentData({});
            return {
                deposit: totals.deposit_amount,
                discount: totals.discount_amount,
                ...(typeof window.erpGetDiscountItems === 'function'
                    ? { discounts: window.erpGetDiscountItems() } : {}),
                free_input: erpBuildFreeInputStoredValue(),
                cash_receipt: String(getVal('erp-cash-receipt') || ''),
                balance_note: String(getVal('erp-balance-note') || '').trim(),
                deposit_confirmed: _erpBoolConfirmed(prev.deposit_confirmed),
                deposit_confirmed_at: prev.deposit_confirmed_at || null,
                deposit_confirmed_by: prev.deposit_confirmed_by || null,
                deposit_confirmed_by_user_id: prev.deposit_confirmed_by_user_id || null,
                balance_confirmed: _erpBoolConfirmed(prev.balance_confirmed),
                balance_confirmed_at: prev.balance_confirmed_at || null,
                balance_confirmed_by: prev.balance_confirmed_by || null,
                balance_confirmed_by_user_id: prev.balance_confirmed_by_user_id || null,
                balance_method: prev.balance_method || null,
                balance_method_text: prev.balance_method_text || null
            };
        })(),
        items
    };

    ERP_PRESERVED_TOP_LEVEL_KEYS.forEach(function (key) {
        if (!Object.prototype.hasOwnProperty.call(prevSd, key) || prevSd[key] == null) {
            return;
        }
        try {
            structured[key] = JSON.parse(JSON.stringify(prevSd[key]));
        } catch (e) {
            structured[key] = prevSd[key];
        }
    });

    const constructionWorkersEl = document.getElementById('erp-construction-workers');
    if (constructionWorkersEl) {
        if (!structured.shipment || typeof structured.shipment !== 'object' || Array.isArray(structured.shipment)) {
            structured.shipment = {};
        }
        structured.shipment.construction_workers = erpNormalizeConstructionWorkers(
            constructionWorkersEl.value
        );
    }

    return structured;
}
