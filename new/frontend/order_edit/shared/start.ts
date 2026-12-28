/** 화면을 열 때 이벤트를 걸고 처음 한 번 할 일을 한다. */
import { ask, offer } from '../../shell/hub';
import { afterFirstFill } from './first-fill';
import { bindAddressSearch } from './address-search';
import {
    bindErpBalanceNoteControls,
    bindErpFreeInputTextField,
    erpBindAllPriceInputs,
    erpBindAmountInput,
    erpCalculateRemaining,
    erpRecalcItemsTotal,
} from './amount-fields';
import { erpParseDepositValue, erpParseDiscountValue, erpParseFreeInputAmountFromField } from './amount-text';
import { initAsReceiveModal } from './as-receive-form';
import { erpRenderAttachments } from './attachment-list';
import { erpBindBalanceMethodControls } from './balance-method';
import { offerOrderEditNames } from './global-names';
import {
    erpBindAutosizeTextareas,
    erpGetItemRows,
    erpOpenFirstItemRow,
    erpRefreshItemRowIndices,
    erpToggleItemRow,
    itemsDesk,
} from './item-rows';
import { erpLoadStructured } from './load';
import { bindTimeControls, fomsMountErpOrderSurface } from './mount';
import { erpNewItemRow } from './new-item-row';
import { ERP_ORDER_ENABLED, isErpOrderDraftMode, syncErpOrderGlobalsFromDom } from './order-id';
import { erpRefreshDepositCoinVisual } from './payment-marks';
import { erpTogglePayment } from './payment-toggle';
import { bindPhoneFormat } from './phone-format';
import { erpSaveStructured } from './save';
import { initErpMobileSecNav } from './sections';
import { bindFactory2, bindFlagQuestion, bindOrderer, bindPartnerWorkers, bindRegional } from './start-orderer';
import { fillErpDateTime } from './times';

type SwapPage = Window & { __erpOrderMainContentSwapListenerBound?: boolean };

function addItem(): void {
    const wrap = document.getElementById('erp-items');
    if (!wrap) return;
    const row = erpNewItemRow({});
    wrap.appendChild(row);
    erpRefreshItemRowIndices();
    const desk = itemsDesk();
    if (desk?.isActive?.()) {
        desk.selectItem(erpGetItemRows().length - 1);
    } else {
        erpToggleItemRow(row, true);
        row.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    erpRecalcItemsTotal();
    erpRenderAttachments();
}

/** 품목이 하나도 없으면 빈 줄 하나를 펴 둔다. */
function showBlankItem(): void {
    const wrap = document.getElementById('erp-items');
    if (!wrap || wrap.children.length > 0) return;
    wrap.appendChild(erpNewItemRow({}));
    erpRefreshItemRowIndices();
    erpOpenFirstItemRow();
    erpRecalcItemsTotal();
}

function startItems(): void {
    // 저장된 주문은 곧 품목을 채운다. 빈 줄을 먼저 만들면 그 줄 몫의 계산기 목록을 괜히 더 받는다.
    afterFirstFill(() => {
        showBlankItem();
        ask<{ init?: () => void }>('ErpItemsMasterDetail')?.init?.();
    });
    // 값을 채우면서 품목 줄을 다시 그리므로, 그 전에 더한 줄은 사라진다.
    document.getElementById('erp-add-item-btn')?.addEventListener('click', () => afterFirstFill(addItem));
}

function bindSaveAndLoad(): void {
    const save = document.getElementById('erp-save-btn');
    // 마우스로 누를 때 글 칸이 커서를 잃으면, 한글을 마저 넣느라 화면이 그 칸으로 올라가 단추가 비켜난다.
    // 그러면 저장이 눌리지 않으므로 커서를 그대로 둔다. 손가락은 막으면 누른 것이 되지 않아 뺀다.
    save?.addEventListener('pointerdown', (event) => {
        if (event.pointerType === 'mouse') event.preventDefault();
    });
    save?.addEventListener('click', erpSaveStructured);
    document.getElementById('erp-load-btn')?.addEventListener('click', () => erpLoadStructured());
}

function bindAmounts(): void {
    erpBindAmountInput(document.querySelector<HTMLInputElement>('#erp-deposit-amount'), erpParseDepositValue, () => {
        erpCalculateRemaining();
        erpRefreshDepositCoinVisual();
    });
    erpBindAmountInput(document.querySelector<HTMLInputElement>('#erp-discount-amount'), erpParseDiscountValue);
    erpBindAmountInput(document.querySelector<HTMLInputElement>('#erp-free-input-amount'), erpParseFreeInputAmountFromField);
    erpBindAllPriceInputs(document.getElementById('erp-items'));
    bindErpFreeInputTextField();
    erpBindBalanceMethodControls();
    bindErpBalanceNoteControls();
}

/** 문서를 다 읽은 뒤 주문서 칸을 묶는다. 저장된 주문은 fomsMountErpOrderSurface 가 받으므로 여기서 또 받지 않는다. */
function startOrderForm(): void {
    syncErpOrderGlobalsFromDom();
    if (!ERP_ORDER_ENABLED) return;
    bindTimeControls();
    erpBindAutosizeTextareas(document);
    offer('erpTogglePayment', erpTogglePayment, { forOldScripts: true });
    bindOrderer();
    bindFlagQuestion();
    bindFactory2();
    bindRegional();
    bindPartnerWorkers();
    bindAddressSearch();
    bindPhoneFormat();
    startItems();
    bindSaveAndLoad();
    initErpMobileSecNav();
    initAsReceiveModal();
    bindAmounts();
    if (!isErpOrderDraftMode()) return;
    fillErpDateTime();
    document.getElementById('erp-order-tab')?.addEventListener('shown.bs.tab', fillErpDateTime);
}

export function startErpOrderShared(): void {
    offerOrderEditNames();
    document.addEventListener('DOMContentLoaded', startOrderForm); // perf-ok: 문서마다 한 번만 울린다
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fomsMountErpOrderSurface); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
    else fomsMountErpOrderSurface();

    const page = window as SwapPage;
    if (page.__erpOrderMainContentSwapListenerBound) return;
    page.__erpOrderMainContentSwapListenerBound = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시
    document.addEventListener('foms:main-content-swapped', () => { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
        ask<() => void>('fomsMountErpOrderSurface')?.();
    });
}
