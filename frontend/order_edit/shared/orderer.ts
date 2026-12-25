/** 발주사 · 지방주문 · 실측일에 맞춰 단계와 칸을 바꾼다. */
import { erpIsDraftBackedOrder } from './order-id';
import { _erpRefreshDepositCoinVisual } from './payment-marks';

export const getOrdererValue =
    window.getOrdererValue ||
    function getOrdererValue() {
        const direct = document.getElementById("erp-orderer-direct");
        const selectEl = document.getElementById("erp-orderer-select");
        const inputEl = document.getElementById("erp-orderer");
        if (direct && direct.checked && inputEl) return (inputEl.value || "").trim();
        if (selectEl) return (selectEl.value || "").trim();
        return inputEl && inputEl.value ? inputEl.value.trim() : "";
    };

export const toggleOrdererUI =
    window.toggleOrdererUI ||
    function toggleOrdererUI() {
        const direct = document.getElementById("erp-orderer-direct");
        const selectEl = document.getElementById("erp-orderer-select");
        const inputEl = document.getElementById("erp-orderer");
        if (!direct || !selectEl || !inputEl) return;
        if (direct.checked) {
            selectEl.classList.add("d-none");
            inputEl.classList.remove("d-none");
            return;
        }
        selectEl.classList.remove("d-none");
        inputEl.classList.add("d-none");
    };

export const erpRefreshSpecCalcForOrderer =
    window.erpRefreshSpecCalcForOrderer ||
    function erpRefreshSpecCalcForOrderer() {
        if (window.ErpSpecCalc && typeof window.ErpSpecCalc.refreshForOrderer === "function") {
            window.ErpSpecCalc.refreshForOrderer(document);
        }
    };

export function erpGetRegionalConstructionType() {
    const selectEl = document.getElementById('erp-regional-construction-type');
    return (selectEl?.value || '').trim();
}

/** 협력사 지방주문인가(상차일 칸 · PUSH 상차일 줄을 보이는 조건, 2026-12-14). */
function erpIsPartnerRegionalOrder() {
    return document.getElementById('erp-regional-order')?.checked === true
        && erpGetRegionalConstructionType() === '협력사 시공';
}

/**
 * 협력사 지방주문의 상차일. 협력사가 아니면 null — 저장 때 키를 빼서 서버 값을 건드리지 않는다.
 * 지방 대시보드 상차 예정일(orders.shipping_scheduled_date)과 같은 칸이다.
 */
export function erpGetPartnerLoadDate() {
    if (!erpIsPartnerRegionalOrder()) return null;
    return (document.getElementById('erp-partner-load-date')?.value || '').trim();
}

export function erpSyncPartnerLoadDateVisibility() {
    const fieldEl = document.getElementById('erp-partner-load-date-field');
    if (!fieldEl) return;
    fieldEl.classList.toggle('d-none', !erpIsPartnerRegionalOrder());
}

export function erpSyncRegionalConstructionTypeVisibility(options = {}) {
    const regionalEl = document.getElementById('erp-regional-order');
    const fieldEl = document.getElementById('erp-regional-construction-type-field');
    const selectEl = document.getElementById('erp-regional-construction-type');
    if (!regionalEl || !fieldEl || !selectEl) return;

    if (regionalEl.checked) {
        fieldEl.classList.remove('d-none');
        // ORDER-FLAG-01: 지방주문 체크박스를 못 만지는 사용자는 구분도 못 바꾼다(서버도 무시한다).
        selectEl.disabled = !!regionalEl.disabled;
        erpSyncPartnerLoadDateVisibility();
        return;
    }

    fieldEl.classList.add('d-none');
    selectEl.disabled = true;
    if (options.clear !== false) {
        selectEl.value = '';
    }
    erpSyncPartnerLoadDateVisibility();
}

/** 저장된 주문이고 서버 단계가 주문접수를 지났는가(새 주문 · 초안은 언제나 아니다). */
function erpSavedStagePastReceived() {
    if (erpIsDraftBackedOrder()) return false;
    const sd = window.__erpLastStructuredData;
    const stage = String((sd && sd.workflow && sd.workflow.stage) || "").trim();
    return stage !== "" && stage !== "RECEIVED" && stage !== "주문접수";
}

/**
 * 발주사가 라홈이 아니면 '본공정 단계'를 '실측'으로 맞춘다 — 새 주문을 쓸 때의 기본값이다
 * (docs/specs/2026-03-04-erp-add-orderer-workflow-default.md).
 *
 * 저장된 주문은 서버 단계가 정본이다. 사람이 발주사를 바꿨을 때만 부르고, 그때도 주문접수인
 * 주문만 한 칸 올려 보여 준다(실측일을 넣을 때의 syncWorkflowStageByMeasurementDate 와 같은 규칙).
 */
export const syncWorkflowStageByOrderer =
    window.syncWorkflowStageByOrderer ||
    function syncWorkflowStageByOrderer() {
        erpRefreshSpecCalcForOrderer();
        if (typeof _erpRefreshDepositCoinVisual === "function") {
            _erpRefreshDepositCoinVisual();
        }
        const orderer = (typeof getOrdererValue === "function" ? getOrdererValue() : "").trim();
        if (orderer === "라홈" || erpSavedStagePastReceived()) return;
        const stageEl = document.getElementById("erp-workflow-stage");
        if (stageEl && stageEl.querySelector('option[value="MEASURE"]')) {
            stageEl.value = "MEASURE";
        }
    };

/**
 * AS 가 진행 중이면 '본공정 단계' select 맨 앞에 저장되지 않는 표시 옵션을 끼운다.
 *
 * AS 축(as_lifecycle)과 본공정 stage 는 직교한다(STATE-AS-01). 그래서 AS 접수해도
 * 드롭다운은 계속 '실측'을 보여줬고, 사용자는 저장이 안 된 것으로 읽었다. 값을 실제로
 * AS_RECEIVED 로 바꾸면 AS 종료 후 되돌릴 근거가 없어 도면·생산·시공 큐에서 주문이
 * 영구 이탈한다(2026-09-04 운영 실측 62건). 그래서 표시만 바꾸고 저장값은 본공정 그대로 둔다.
 *
 * @param {boolean} [force] AS 접수 직후처럼 data 속성 갱신 전에도 켜야 할 때 true.
 */
export function erpApplyAsStageDisplay(force) {
    const stageEl = document.getElementById('erp-workflow-stage');
    if (!stageEl) return;
    const existing = stageEl.querySelector('option[data-erp-as-display]');
    if (existing) existing.remove();
    stageEl.removeAttribute('title');
    const active = force === true || (stageEl.dataset.erpAsActive || '') === '1';
    if (!active) return;
    const asLabel = (stageEl.dataset.erpAsLabel || '').trim() || '접수';
    const current = stageEl.selectedIndex >= 0 ? stageEl.options[stageEl.selectedIndex] : null;
    let mainLabel = current ? (current.textContent || '').trim() : '';
    if (mainLabel === '-') mainLabel = '';  // 빈 선택 placeholder 는 본공정이 아니다
    const opt = document.createElement('option');
    opt.value = '';
    opt.disabled = true;
    opt.setAttribute('data-erp-as-display', '1');
    // '접수'/'처리' 는 진행 중이라 '중' 을 붙이고, '완료' 는 끝난 상태라 안 붙인다
    // ('AS 완료 중' 은 뜻이 어긋난다).
    const asPhrase = asLabel === '완료' ? 'AS 완료' : ('AS ' + asLabel + ' 중');
    // select 실측 폭이 163px(가용 129px)라 '본공정: X' 를 붙이면 195px 로 잘린다
    // (2026-09-04 스테이징 실측). 보이는 글자는 짧게 두고 본공정은 title 로 넘긴다.
    // 레거시로 stage 가 AS_* 인 주문은 그 값이 옵션 목록에 없어 선택이 비어 있다 -
    // 없는 본공정을 지어내지 않는다.
    opt.textContent = asPhrase;
    const tip = mainLabel ? (asPhrase + ' · 본공정: ' + mainLabel) : asPhrase;
    opt.title = tip;
    stageEl.title = tip;
    stageEl.insertBefore(opt, stageEl.firstChild);
    stageEl.selectedIndex = 0;
}

/**
 * AS 접수가 바꾼 AS 상태를 화면에 적는다. 끝난 AS 를 다시 접수하면 화면을 그릴 때 적힌 '완료'가 남아 있어, 단계 칸과
 * 배지가 새로 고칠 때까지 'AS 완료'로 보인다.
 */
export function erpShowRegisteredAsStatus(stageEl, newStatus) {
    const label = { AS_RECEIVED: '접수', AS: '처리' }[newStatus] || '접수';
    if (stageEl) {
        stageEl.dataset.erpAsActive = '1'; // 최신 내용을 다시 읽어 채워도 AS 표시가 남는다
        stageEl.dataset.erpAsLabel = label;
    }
    const badge = document.querySelector('[data-erp-as-status].badge, .erp-mobile-stage-row__as');
    if (badge) {
        badge.setAttribute('data-erp-as-status', newStatus || 'AS_RECEIVED');
        badge.textContent = 'AS: ' + label;
    }
    erpApplyAsStageDisplay(true);
}

export const syncWorkflowStageByMeasurementDate =
    window.syncWorkflowStageByMeasurementDate ||
    function syncWorkflowStageByMeasurementDate() {
        const measurementDateEl = document.getElementById("erp-measurement-date");
        const stageEl = document.getElementById("erp-workflow-stage");
        if (!measurementDateEl || !stageEl) return;
        const hasMeasurementDate = (measurementDateEl.value || "").trim() !== "";
        const current = String(stageEl.value || "").trim();
        const orderer = (typeof getOrdererValue === "function" ? getOrdererValue() : "").trim();
        const isLahomLike = !orderer || orderer === "라홈";
        // 서버 자동 전진/복귀와 동일: RECEIVED↔MEASURE 1칸만. 도면 이후는 유지.
        if (hasMeasurementDate && (!current || current === "RECEIVED") &&
                stageEl.querySelector('option[value="MEASURE"]')) {
            stageEl.value = "MEASURE";
        } else if (!hasMeasurementDate && current === "MEASURE" && isLahomLike &&
                stageEl.querySelector('option[value="RECEIVED"]')) {
            stageEl.value = "RECEIVED";
        }
        if (window.FOMS_STAGE_OVERRIDE &&
                typeof window.FOMS_STAGE_OVERRIDE.noteCurrentStage === "function") {
            window.FOMS_STAGE_OVERRIDE.noteCurrentStage(stageEl.value);
        }
    };

export const adjustTextareaHeight =
    window.adjustTextareaHeight ||
    function adjustTextareaHeight(textarea) {
        if (!textarea) return;
        textarea.style.height = "auto";
        textarea.style.height = textarea.scrollHeight + "px";
    };
