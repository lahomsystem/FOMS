/** 주문서의 값을 저장할 꼴로 모은다. */
import { ask } from '../../shell/hub';
import { erpBuildFreeInputStoredValue } from './amount-text';
import { erpBuildTotals, erpCoerceAmount, erpParseFreeInputAmount } from './amounts';
import { erpNormalizeConstructionWorkers } from './names';
import { getOrdererValue } from './orderer';
import { erpNormalizePaymentData } from './payment-marks';
import type { DiscountLine, OrderDocument, OrderItem, OrderTotals, SavedPayment, SpecRow } from './types';
import { erpBoolConfirmed } from './words';

/** 주문서에서 모은 것. 서버로 보내는 칸이 화면에서 읽는 것보다 조금 더 많다. */
interface CollectedOrder extends OrderDocument {
    entity_type: 'order_structured';
    assignments?: unknown;
    schedule: {
        measurement: { date: string; time: string };
        construction: { raw: string; date: string; time: string };
    };
}

/** 품목 한 줄. 화면에 있는 칸은 이름 그대로 모두 담는다. */
interface CollectedItem extends OrderItem {
    [cell: string]: unknown;
}

/**
 * 주문서에 칸이 없는 것. 저장하면 주문 내용이 통째로 바뀌므로 화면 사본의 값을 그대로 다시 보낸다(AS 접수 내용 등).
 * 사람이 여기서 고친 것이 아니라서, 자동 저장은 '고친 것이 있나'를 볼 때 이 칸들을 뺀다.
 * 도면 · 할 일 · 고객 확인 · 채널톡 기록은 서버가 제 값을 지키므로 보내지 않는다(save.ts 의 ERP_LOCAL_ONLY_TRACE_KEYS).
 */
export const ERP_PRESERVED_TOP_LEVEL_KEYS = [
    'shipment',
    'assignments',
    'meta',
    'estimate_preview',
] as const;

/** 단계의 차례. 옛 주문에는 한글로 적힌 것도 있다. */
const STAGE_RANK = new Map<string, number>([
    ['RECEIVED', 0], ['주문접수', 0],
    ['MEASURE', 1], ['실측', 1],
    ['DRAWING', 2], ['도면', 2],
    ['CONFIRM', 3], ['고객컨펌', 3],
    ['PRODUCTION', 4], ['생산', 4],
    ['CONSTRUCTION', 5], ['시공', 5],
    ['CS', 6], ['COMPLETED', 7], ['완료', 7],
]);

type FormCell = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

function erpCellValue(id: string): string {
    return document.querySelector<FormCell>(`#${id}`)?.value || '';
}

function erpCellChecked(id: string): boolean {
    return !!document.querySelector<HTMLInputElement>(`#${id}`)?.checked;
}

function erpCollectSpecRows(row: HTMLElement): SpecRow[] {
    const specRows: SpecRow[] = [];
    row.querySelectorAll('.erp-spec-row').forEach(sr => {
        const size = (name: string): string => (sr.querySelector<HTMLInputElement>(`[data-erp="${name}"]`)?.value ?? '').trim();
        const w = size('spec_width');
        const d = size('spec_depth');
        const h = size('spec_height');
        if (w || d || h) specRows.push({ spec_width: w, spec_depth: d, spec_height: h });
    });
    return specRows;
}

/** 규격을 품목에 담는다. 규격 글은 사람이 적은 것이면 그대로 두고, 화면이 만든 것이면 규격 줄로 다시 만든다. */
function erpPutSpec(obj: CollectedItem, row: HTMLElement): void {
    const specRows = erpCollectSpecRows(row);
    const rawSpec = String(obj.spec || '').trim();
    const derived = row.querySelector<HTMLElement>('[data-erp="spec"]')?.dataset.erpSpecDerived === '1';
    const first = specRows[0];
    obj.spec_rows = specRows;
    obj.spec_width = first ? first.spec_width : '';
    obj.spec_depth = first ? first.spec_depth : '';
    obj.spec_height = first ? first.spec_height : '';
    const joined = specRows.map(sr => [sr.spec_width, sr.spec_depth, sr.spec_height].filter(Boolean).join('x')).join(', ');
    obj.spec = rawSpec && !derived ? rawSpec : (joined || rawSpec);
}

/** 품목 한 줄을 모은다. `price` 는 합계에 더할 금액이다. */
function erpCollectItem(row: HTMLElement): { obj: CollectedItem; price: number } {
    const obj: CollectedItem = {};
    // 품목마다 붙은 번호를 그대로 돌려보낸다. 이 주문에 없던 번호는 서버가 버리고 새로 붙인다.
    if (row.dataset.itemUid) obj.uid = row.dataset.itemUid;
    row.querySelectorAll<HTMLInputElement>('[data-erp]').forEach(inp => {
        if (inp.closest('.erp-spec-row')) return;
        obj[inp.dataset.erp || ''] = inp.type === 'checkbox' ? !!inp.checked : inp.value;
    });
    erpPutSpec(obj, row);
    if (obj.price) {
        const digits = String(obj.price).replace(/[^0-9]/g, '');
        if (digits) obj.price = parseInt(digits, 10);
    }
    const price = typeof obj.price === 'number' && Number.isFinite(obj.price) ? obj.price : 0;
    // 규격으로 값을 계산해 둔 품목이면 계산한 내용도 함께 담는다.
    if (ask<boolean>('ERP_SPEC_PICKER_ENABLED')) {
        try {
            ask<{ collectPricing(row: HTMLElement, item: OrderItem): void }>('ErpSpecCalc')?.collectPricing(row, obj);
        } catch (e) {
            console.warn('[erp-spec-calc] collect 실패', e);
        }
    }
    return { obj, price };
}

/** 시각을 고르는 칸의 값. '직접 입력'을 골랐으면 옆 칸에 적은 글을 쓴다. */
function erpScheduleTime(id: string): string {
    const picked = erpCellValue(`${id}-select`);
    return picked === '__direct__' ? erpCellValue(id) : picked;
}

function erpCollectParties(): OrderDocument['parties'] {
    const names = erpNormalizeConstructionWorkers(erpCellValue('erp-manager'));
    return {
        customer: { name: erpCellValue('erp-customer-name'), phone: erpCellValue('erp-customer-phone') },
        orderer: { name: getOrdererValue() },
        // 담당자가 여럿이면 맨 앞 사람이 대표다.
        manager: { name: names[0] || '', names },
    };
}

/** 저장할 단계. 다음 단계로 한 칸 가는 것만 화면을 따르고, 뒤로 가거나 건너뛴 것은 서버 단계를 지킨다. */
function erpStageToSave(formStage: string, prevStage: string): string {
    const formRank = STAGE_RANK.get(formStage) ?? -1;
    const prevRank = STAGE_RANK.get(prevStage) ?? -1;
    const bothKnown = formRank >= 0 && prevRank >= 0;
    if (bothKnown && formRank !== prevRank + 1) return prevStage;
    return formStage || prevStage;
}

function erpCollectWorkflow(prevSd: OrderDocument): OrderDocument['workflow'] {
    const prev = prevSd.workflow && typeof prevSd.workflow === 'object' && !Array.isArray(prevSd.workflow) ? prevSd.workflow : {};
    const workflow: { stage?: string | null } = JSON.parse(JSON.stringify(prev));
    workflow.stage = erpStageToSave(erpCellValue('erp-workflow-stage'), String(prev.stage || '').trim());
    return workflow;
}

/** 입금 확인은 이 화면의 칸이 아니라 단추로 따로 저장하므로 화면 사본의 값을 그대로 보낸다. */
function erpCollectPayment(totals: OrderTotals, prevSd: OrderDocument): SavedPayment {
    const prev = erpNormalizePaymentData(prevSd);
    const discountLines = ask<() => DiscountLine[]>('erpGetDiscountItems');
    return {
        deposit: totals.deposit_amount,
        discount: totals.discount_amount,
        ...(discountLines ? { discounts: discountLines() } : {}),
        free_input: erpBuildFreeInputStoredValue(),
        cash_receipt: erpCellValue('erp-cash-receipt'),
        balance_note: erpCellValue('erp-balance-note').trim(),
        deposit_confirmed: erpBoolConfirmed(prev.deposit_confirmed),
        deposit_confirmed_at: prev.deposit_confirmed_at || null,
        deposit_confirmed_by: prev.deposit_confirmed_by || null,
        deposit_confirmed_by_user_id: prev.deposit_confirmed_by_user_id || null,
        balance_confirmed: erpBoolConfirmed(prev.balance_confirmed),
        balance_confirmed_at: prev.balance_confirmed_at || null,
        balance_confirmed_by: prev.balance_confirmed_by || null,
        balance_confirmed_by_user_id: prev.balance_confirmed_by_user_id || null,
        balance_method: prev.balance_method || null,
        balance_method_text: prev.balance_method_text || null,
    };
}

/** 주문서에 칸이 없는 것을 화면 사본에서 옮기고, 시공자 칸이 있으면 그 값으로 바꾼다. */
function erpPutKeptParts(structured: CollectedOrder, prevSd: OrderDocument & { assignments?: unknown }): void {
    for (const key of ERP_PRESERVED_TOP_LEVEL_KEYS) {
        if (prevSd[key] != null) structured[key] = JSON.parse(JSON.stringify(prevSd[key]));
    }
    const workers = document.querySelector<FormCell>('#erp-construction-workers');
    if (!workers) return;
    const kept = structured.shipment;
    const shipment = kept && typeof kept === 'object' && !Array.isArray(kept) ? kept : {};
    shipment.construction_workers = erpNormalizeConstructionWorkers(workers.value);
    structured.shipment = shipment;
}

/** 주문서를 저장할 꼴로 모은다. 칸의 차례까지 자동 저장이 견주므로 차례를 바꾸지 않는다. */
export function erpCollectStructured(): CollectedOrder {
    // 품목 자리는 주문서에 늘 있다.
    const rows = Array.from(document.getElementById('erp-items')!.querySelectorAll<HTMLElement>('.erp-item-row'));
    const items = rows.map(erpCollectItem);
    const totals = erpBuildTotals(
        items.reduce((sum, item) => sum + item.price, 0),
        erpCoerceAmount(erpCellValue('erp-deposit-amount')),
        erpCoerceAmount(erpCellValue('erp-discount-amount')),
        erpParseFreeInputAmount(),
    );
    const last = window.__erpLastStructuredData;
    const prevSd: OrderDocument = last && typeof last === 'object' ? last : {};
    const address = erpCellValue('erp-address').trim();

    const structured: CollectedOrder = {
        entity_type: 'order_structured',
        totals,
        parties: erpCollectParties(),
        site: { address_main: address, address_detail: '', address_full: address },
        schedule: {
            measurement: { date: erpCellValue('erp-measurement-date'), time: erpScheduleTime('erp-measurement-time') },
            construction: { raw: '', date: erpCellValue('erp-construction-date'), time: erpScheduleTime('erp-construction-time') },
        },
        notes: {
            phone_note: erpCellValue('erp-phone-note'),
            address_note: erpCellValue('erp-address-note'),
            measurement_note: erpCellValue('erp-measurement-note'),
            construction_note: erpCellValue('erp-construction-note'),
        },
        workflow: erpCollectWorkflow(prevSd),
        flags: {
            urgent: erpCellChecked('erp-urgent-flag'),
            urgent_reason: erpCellValue('erp-urgent-reason'),
            factory2: erpCellChecked('erp-factory2'),
            // 부재 · 콜백 표시다. 비고에 섞으면 실측 화면에도 나온다.
            happy_call: erpCellValue('erp-happy-call'),
        },
        payment: erpCollectPayment(totals, prevSd),
        items: items.map(item => item.obj),
    };
    erpPutKeptParts(structured, prevSd);
    return structured;
}
