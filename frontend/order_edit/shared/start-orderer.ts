/** 발주사 · 지방주문 · 시공 담당자 칸을 이벤트에 묶는다. */
import { ask } from '../../shell/hub';
import { factory2Label } from './company';
import { erpNormalizeConstructionWorkers } from './names';
import { isErpOrderDraftMode } from './order-id';
import {
    erpRefreshSpecCalcForOrderer,
    erpSyncPartnerLoadDateVisibility,
    erpSyncRegionalConstructionTypeVisibility,
    syncWorkflowStageByOrderer,
    toggleOrdererUI,
} from './orderer';
import { erpRefreshDepositCoinVisual } from './payment-marks';

type FlagPage = Window & { __fomsOrderFlagConfirmBound?: boolean };

const FLAG_NAMES: Record<string, () => string> = {
    'erp-factory2': factory2Label,
    'erp-regional-order': () => '지방주문',
};

/** 코드로 값을 넣은 뒤 사람이 고친 것처럼 알린다. 자동 저장과 이름표 칸이 이 소식을 듣는다. */
function tellChanged(box: HTMLElement): void {
    box.dispatchEvent(new Event('input', { bubbles: true }));
    box.dispatchEvent(new Event('change', { bubbles: true }));
}

export function bindOrderer(): void {
    document.getElementById('erp-orderer-direct')?.addEventListener('change', () => {
        toggleOrdererUI();
        syncWorkflowStageByOrderer();
    });
    toggleOrdererUI();
    document.getElementById('erp-orderer-select')?.addEventListener('change', syncWorkflowStageByOrderer);
    const typed = document.getElementById('erp-orderer');
    typed?.addEventListener('input', syncWorkflowStageByOrderer);
    typed?.addEventListener('change', syncWorkflowStageByOrderer);
    if (isErpOrderDraftMode()) {
        syncWorkflowStageByOrderer();
        return;
    }
    // 저장된 주문은 서버가 준 단계로 이미 채워졌을 수 있어 단계는 건드리지 않는다.
    erpRefreshSpecCalcForOrderer();
    erpRefreshDepositCoinVisual();
}

function askFlag(event: Event): void {
    const box = event.target;
    if (!(box instanceof HTMLInputElement) || box.type !== 'checkbox') return;
    const name = FLAG_NAMES[box.id]?.();
    if (!name) return;
    const on = box.checked;
    if (window.confirm(on ? `'${name}'을(를) 켤까요?` : `'${name}'을(를) 끌까요?`)) return;
    box.checked = !on;
    event.stopPropagation();
}

/**
 * 견적서 회사와 지방 현황이 갈리는 값이라 켜고 끌 때 모두 묻는다.
 * 자동 저장보다 먼저 들어야 '취소'한 값이 저장되지 않으므로 문서에서 내려가는 길에 듣는다.
 */
export function bindFlagQuestion(): void {
    const page = window as FlagPage;
    if (page.__fomsOrderFlagConfirmBound) return;
    page.__fomsOrderFlagConfirmBound = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시
    document.addEventListener('change', askFlag, true); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
}

export function bindFactory2(): void {
    const box = document.querySelector<HTMLInputElement>('#erp-factory2');
    box?.addEventListener('change', () => {
        ask<() => void>('erpInvalidateEstimateCache')?.();
        ask<(on: boolean) => void>('erpApplyEstimateFactory2Variant')?.(box.checked);
    });
}

/** 지방주문을 켜면 담당자를 양산지사로 할지 묻는다. 아니라고 하면 비워 둔다. */
export function bindRegional(): void {
    const box = document.querySelector<HTMLInputElement>('#erp-regional-order');
    box?.addEventListener('change', () => {
        erpSyncRegionalConstructionTypeVisibility({ clear: !box.checked });
        const manager = document.querySelector<HTMLInputElement>('#erp-manager');
        if (!box.checked || !manager || erpNormalizeConstructionWorkers(manager.value).includes('양산지사')) return;
        manager.value = window.confirm('담당자를 양산지사로 지정할까요?') ? '양산지사' : '';
        tellChanged(manager);
    });
    erpSyncRegionalConstructionTypeVisibility({ clear: false });
}

/** 협력사 시공을 고르면 시공 담당자에 양산지사를 더한다. */
export function bindPartnerWorkers(): void {
    const kind = document.querySelector<HTMLSelectElement>('#erp-regional-construction-type');
    kind?.addEventListener('change', () => {
        erpSyncPartnerLoadDateVisibility();
        if (kind.value !== '협력사 시공') return;
        const workers = document.querySelector<HTMLTextAreaElement>('#erp-construction-workers');
        // 품목마다 시공 담당자를 나눈 주문은 칸이 잠겨 있다. 그때는 출고표에서 고친다.
        if (!workers || workers.readOnly || erpNormalizeConstructionWorkers(workers.value).includes('양산지사')) return;
        const before = workers.value.trim();
        workers.value = before ? `${before}\n양산지사` : '양산지사';
        tellChanged(workers);
    });
}
