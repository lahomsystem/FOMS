/** 발주사 · 지방주문 · 실측일에 맞춰 단계와 칸을 바꾼다. */
import { ask } from '../../shell/hub';
import { defaultOrderer } from './company';
import { erpIsDraftBackedOrder } from './order-id';
import { erpRefreshDepositCoinVisual } from './payment-marks';

type Select = HTMLSelectElement;
type Input = HTMLInputElement;

export function getOrdererValue(): string {
    const direct = document.querySelector<Input>("#erp-orderer-direct");
    const selectEl = document.querySelector<Select>("#erp-orderer-select");
    const inputEl = document.querySelector<Input>("#erp-orderer");
    if (direct && direct.checked && inputEl) return (inputEl.value || "").trim();
    if (selectEl) return (selectEl.value || "").trim();
    return inputEl && inputEl.value ? inputEl.value.trim() : "";
}

export function toggleOrdererUI(): void {
    const direct = document.querySelector<Input>("#erp-orderer-direct");
    const selectEl = document.querySelector<Select>("#erp-orderer-select");
    const inputEl = document.querySelector<Input>("#erp-orderer");
    if (!direct || !selectEl || !inputEl) return;
    if (direct.checked) {
        selectEl.classList.add("d-none");
        inputEl.classList.remove("d-none");
        return;
    }
    selectEl.classList.remove("d-none");
    inputEl.classList.add("d-none");
}

export function erpRefreshSpecCalcForOrderer(): void {
    ask<{ refreshForOrderer?: (root: Document) => void }>("ErpSpecCalc")?.refreshForOrderer?.(document);
}

export function erpGetRegionalConstructionType(): string {
    const selectEl = document.querySelector<Select>('#erp-regional-construction-type');
    return (selectEl?.value || '').trim();
}

/** 협력사 지방주문인가(상차일 칸과 푸시 글의 상차일 줄을 이때만 보인다). */
function erpIsPartnerRegionalOrder(): boolean {
    return document.querySelector<Input>('#erp-regional-order')?.checked === true
        && erpGetRegionalConstructionType() === '협력사 시공';
}

/** 협력사 지방주문의 상차일(지방 대시보드의 상차 예정일). 협력사가 아니면 null 을 주어, 저장할 때 이 칸을 보내지 않고 서버 값을 그대로 둔다. */
export function erpGetPartnerLoadDate(): string | null {
    if (!erpIsPartnerRegionalOrder()) return null;
    return (document.querySelector<Input>('#erp-partner-load-date')?.value || '').trim();
}

export function erpSyncPartnerLoadDateVisibility(): void {
    const fieldEl = document.getElementById('erp-partner-load-date-field');
    if (!fieldEl) return;
    fieldEl.classList.toggle('d-none', !erpIsPartnerRegionalOrder());
}

export function erpSyncRegionalConstructionTypeVisibility(options: { clear?: boolean } = {}): void {
    const regionalEl = document.querySelector<Input>('#erp-regional-order');
    const fieldEl = document.getElementById('erp-regional-construction-type-field');
    const selectEl = document.querySelector<Select>('#erp-regional-construction-type');
    if (!regionalEl || !fieldEl || !selectEl) return;

    if (regionalEl.checked) {
        fieldEl.classList.remove('d-none');
        // 지방주문 체크박스를 못 만지는 사용자는 구분도 못 바꾼다(서버도 무시한다).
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
function erpSavedStagePastReceived(): boolean {
    if (erpIsDraftBackedOrder()) return false;
    const sd = window.__erpLastStructuredData;
    const stage = String((sd && sd.workflow && sd.workflow.stage) || "").trim();
    return stage !== "" && stage !== "RECEIVED" && stage !== "주문접수";
}

/**
 * 새 주문을 쓸 때 발주사가 우리 회사가 아니면 '본공정 단계'를 '실측'으로 맞춘다. 저장된 주문은 서버에 적힌 단계를 따른다.
 * 사람이 발주사를 바꿨을 때만 부르고, 그때도 주문접수인 주문만 한 칸 올려 보여 준다.
 */
export function syncWorkflowStageByOrderer(): void {
    erpRefreshSpecCalcForOrderer();
    erpRefreshDepositCoinVisual();
    const orderer = getOrdererValue().trim();
    if (orderer === defaultOrderer() || erpSavedStagePastReceived()) return;
    const stageEl = document.querySelector<Select>("#erp-workflow-stage");
    if (stageEl && stageEl.querySelector('option[value="MEASURE"]')) {
        stageEl.value = "MEASURE";
    }
}

/**
 * AS 가 진행 중이면 '본공정 단계' 고르기 맨 앞에 'AS 접수 중' 같은 표시를 끼운다. 표시가 없으면 AS 를 접수해도 '실측'으로 보여
 * 저장이 안 된 줄 안다. 단계 값을 AS 로 바꾸면 AS 가 끝난 뒤 돌아갈 단계를 알 수 없어 주문이 도면 · 생산 · 시공 목록에서
 * 사라지므로, 보이는 것만 바꾸고 저장하는 값은 그대로 둔다. `force` 는 AS 를 접수한 바로 뒤처럼 화면에 AS 표시가 적히기 전에도 켠다.
 */
export function erpApplyAsStageDisplay(force?: boolean): void {
    const stageEl = document.querySelector<Select>('#erp-workflow-stage');
    if (!stageEl) return;
    const existing = stageEl.querySelector('option[data-erp-as-display]');
    if (existing) existing.remove();
    stageEl.removeAttribute('title');
    const active = force === true || (stageEl.dataset.erpAsActive || '') === '1';
    if (!active) return;
    const asLabel = (stageEl.dataset.erpAsLabel || '').trim() || '접수';
    const current = stageEl.selectedIndex >= 0 ? stageEl.options[stageEl.selectedIndex] : null;
    let mainLabel = current ? (current.textContent || '').trim() : '';
    if (mainLabel === '-') mainLabel = '';  // '-' 는 아직 고르지 않았다는 표시다
    const opt = document.createElement('option');
    opt.value = '';
    opt.disabled = true;
    opt.setAttribute('data-erp-as-display', '1');
    // '접수'/'처리' 는 진행 중이라 '중' 을 붙이고, '완료' 는 끝난 상태라 안 붙인다
    // ('AS 완료 중' 은 뜻이 어긋난다).
    const asPhrase = asLabel === '완료' ? 'AS 완료' : ('AS ' + asLabel + ' 중');
    // 고르기 칸이 좁아 본공정까지 적으면 잘린다. 보이는 글은 짧게 두고 본공정은 마우스를 올리면 나오는 글에 적는다.
    // 옛 주문은 단계 값이 AS 라 고른 것이 비어 있다. 그때는 본공정을 지어내지 않는다.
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
export function erpShowRegisteredAsStatus(stageEl: HTMLElement | null, newStatus: string | null | undefined): void {
    const labels: Record<string, string> = { AS_RECEIVED: '접수', AS: '처리' };
    const label = labels[String(newStatus)] || '접수';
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

export function syncWorkflowStageByMeasurementDate(): void {
    const measurementDateEl = document.querySelector<Input>("#erp-measurement-date");
    const stageEl = document.querySelector<Select>("#erp-workflow-stage");
    if (!measurementDateEl || !stageEl) return;
    const hasMeasurementDate = (measurementDateEl.value || "").trim() !== "";
    const current = String(stageEl.value || "").trim();
    const orderer = getOrdererValue().trim();
    const isLahomLike = !orderer || orderer === defaultOrderer();
    // 서버가 단계를 저절로 옮기는 규칙과 같다. 주문접수와 실측 사이만 오가고 도면부터는 그대로 둔다.
    if (hasMeasurementDate && (!current || current === "RECEIVED") &&
            stageEl.querySelector('option[value="MEASURE"]')) {
        stageEl.value = "MEASURE";
    } else if (!hasMeasurementDate && current === "MEASURE" && isLahomLike &&
            stageEl.querySelector('option[value="RECEIVED"]')) {
        stageEl.value = "RECEIVED";
    }
    ask<{ noteCurrentStage?: (stage: string) => void }>("FOMS_STAGE_OVERRIDE")?.noteCurrentStage?.(stageEl.value);
}

export function adjustTextareaHeight(textarea: HTMLElement | null | undefined): void {
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = textarea.scrollHeight + "px";
}
