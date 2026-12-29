/** 금액 칸에 쉼표와 원을 붙이고 합계를 다시 셈한다. */
import { ask } from '../../shell/hub';
import { erpFormatDepositDisplay, erpFormatMoneyKRW, erpParseDepositValue, erpParseDiscountValue } from './amount-text';
import { erpBuildTotals, erpCoerceAmount, erpParseFreeInputAmount } from './amounts';
import { freeStartHidden } from './start-hidden';

type Input = HTMLInputElement;

/** 글자를 치는 자리(커서)를 옮긴다. 아이폰은 값을 바꾼 직후 커서를 끝으로 되돌리기도 해서 다음 장면에 한 번 더 본다. */
function applyAmountCaret(el: Input, pos: number): void {
    try {
        el.setSelectionRange(pos, pos);
    } catch {
        return; // 커서를 옮길 수 없는 칸이면 그대로 둔다. 값은 이미 들어갔다.
    }
    window.requestAnimationFrame(function () {
        if (document.activeElement !== el || el.selectionStart === pos) return;
        try {
            el.setSelectionRange(pos, pos);
        } catch {
            // 그새 커서를 옮길 수 없게 됐으면 그대로 둔다. 값에는 영향이 없다.
        }
    });
}

function setAmountCaretBeforeSuffix(el: Input): void {
    if (!el.value.endsWith('원')) return;
    applyAmountCaret(el, Math.max(0, el.value.length - 1));
}

/** 중간 숫자를 고쳐도 커서가 끝으로 튀지 않게, 뒤에서부터 센 자리를 지킨다. '원' 뒤로는 가지 않는다. */
function restoreAmountCaret(el: Input, prevValue: string, prevCaret: number | null, formatted: string): void {
    const caret = prevCaret == null ? prevValue.length : prevCaret;
    const fromEnd = Math.max(1, prevValue.length - caret);
    applyAmountCaret(el, Math.max(0, formatted.length - fromEnd));
}

/** 커서가 '원' 뒤에 있으면 '원' 대신 마지막 숫자를 지운다. 지웠으면 true 를 준다. */
function deleteErpAmountDigitBeforeSuffix(el: Input, recalc: () => void): boolean {
    const value = el.value;
    const start = el.selectionStart;
    if (!value.endsWith('원') || start !== el.selectionEnd || start !== value.length) return false;
    const raw = value.replace(/[^0-9]/g, '');
    if (!raw) return false;
    const nextRaw = raw.slice(0, -1);
    el.value = nextRaw ? erpFormatDepositDisplay(parseInt(nextRaw, 10)) : '';
    setAmountCaretBeforeSuffix(el);
    recalc();
    return true;
}

function reformatTypedAmount(el: Input, recalc: () => void): void {
    const prevValue = el.value;
    const prevCaret = el.selectionStart;
    const raw = prevValue.replace(/[^0-9]/g, '');
    if (!raw) {
        if (el.value !== '') el.value = '';
        recalc();
        return;
    }
    const formatted = erpFormatDepositDisplay(parseInt(raw, 10));
    if (el.value !== formatted) el.value = formatted;
    restoreAmountCaret(el, prevValue, prevCaret, formatted);
    recalc();
}

/** 금액을 치면 쉼표와 '원'을 붙이고, 지우기 단추는 '원' 앞의 숫자부터 지우게 한다. */
export function erpBindAmountInput(inputEl: Input | null, parseFn?: (() => number) | null, onRecalc?: () => void): void {
    if (!inputEl || inputEl.dataset.erpAmountBound === '1') return;
    inputEl.dataset.erpAmountBound = '1';
    const recalc = typeof onRecalc === 'function' ? onRecalc : erpCalculateRemaining;

    inputEl.addEventListener('keydown', function (event) {
        if (event.key !== 'Backspace') return;
        if (deleteErpAmountDigitBeforeSuffix(inputEl, recalc)) event.preventDefault();
    });
    inputEl.addEventListener('beforeinput', function (event) {
        if (event.inputType !== 'deleteContentBackward') return;
        if (deleteErpAmountDigitBeforeSuffix(inputEl, recalc)) event.preventDefault();
    });
    inputEl.addEventListener('input', function () {
        reformatTypedAmount(inputEl, recalc);
    });
    inputEl.addEventListener('change', function () {
        const num = typeof parseFn === 'function' ? parseFn() : erpCoerceAmount(inputEl.value);
        inputEl.value = erpFormatDepositDisplay(num);
        recalc();
    });
}

export function erpSumItemsSubtotal(scope?: ParentNode | null): number {
    const root = scope || document.getElementById('erp-items');
    if (!root) return 0;
    let sum = 0;
    root.querySelectorAll<Input>('[data-erp="price"]').forEach(function (inp) {
        const digits = String(inp.value || '').replace(/[^0-9]/g, '');
        if (digits) sum += parseInt(digits, 10);
    });
    return sum;
}

/** 출고가 합계를 다시 쓰고, 품목 목록 옆의 합계도 맞춘다. */
function showItemsTotal(totalEl: HTMLElement, sum: number): ReturnType<typeof erpBuildTotals> {
    const totals = erpBuildTotals(sum, erpParseDepositValue(), erpParseDiscountValue(), erpParseFreeInputAmount());
    totalEl.textContent = erpFormatMoneyKRW(totals.shipping_price);
    totalEl.dataset.itemsSubtotal = String(sum);
    ask<{ syncRailTotal?: () => void }>('ErpItemsMasterDetail')?.syncRailTotal?.();
    return totals;
}

export function erpRecalcItemsTotal(): void {
    const itemsWrap = document.getElementById('erp-items');
    const totalEl = document.getElementById('erp-items-total');
    if (!itemsWrap || !totalEl) return;
    const sum = erpSumItemsSubtotal(itemsWrap);
    showItemsTotal(totalEl, sum);
    const showAmountRows = sum > 0 && Number.isFinite(sum);
    ['erp-discount-section', 'erp-remaining-section', 'erp-free-input-section', 'erp-cash-receipt-section'].forEach(function (id) {
        const section = document.getElementById(id);
        if (!section) return;
        freeStartHidden(section);
        section.style.display = showAmountRows ? '' : 'none';
    });
    const balanceNoteToggle = document.getElementById('erp-balance-note-toggle-row');
    if (balanceNoteToggle) balanceNoteToggle.hidden = !showAmountRows;
    const extraItems = document.getElementById('erp-extra-items'); // PC 는 첫 줄처럼 늘 보인다
    if (extraItems) extraItems.hidden = !showAmountRows && extraItems.classList.contains('order-extras--mobile');
    const balanceNoteSection = document.getElementById('erp-balance-note-section');
    if (balanceNoteSection) balanceNoteSection.hidden = !showAmountRows || !erpIsBalanceNoteSectionOpen();
    erpUpdateBalanceNoteToggleUi();
    erpCalculateRemaining();
}

function erpIsBalanceNoteSectionOpen(): boolean {
    const section = document.getElementById('erp-balance-note-section');
    if (!section) return false;
    return section.dataset.erpOpen === '1';
}

const balanceNoteField = (): Input | HTMLTextAreaElement | null => document.querySelector<Input | HTMLTextAreaElement>('#erp-balance-note');

export function erpSetBalanceNoteSectionOpen(open: boolean, opts?: { clearValue?: boolean }): void {
    opts = opts || {};
    const section = document.getElementById('erp-balance-note-section');
    if (!section) return;
    section.dataset.erpOpen = open ? '1' : '0';
    section.hidden = !open;
    if (!open && opts.clearValue !== false) {
        const noteEl = balanceNoteField();
        if (noteEl) noteEl.value = '';
    }
    erpUpdateBalanceNoteToggleUi();
}

function erpUpdateBalanceNoteToggleUi(): void {
    const toggleBtn = document.getElementById('erp-balance-note-toggle');
    if (!toggleBtn) return;
    const open = erpIsBalanceNoteSectionOpen();
    toggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    toggleBtn.textContent = open ? '−' : '+';
    toggleBtn.title = open ? '잔금 메모 삭제' : '잔금 메모 추가';
    toggleBtn.setAttribute('aria-label', toggleBtn.title);
}

export function erpToggleBalanceNoteSection(): void {
    if (erpIsBalanceNoteSectionOpen()) {
        erpSetBalanceNoteSectionOpen(false, { clearValue: true });
        return;
    }
    erpSetBalanceNoteSectionOpen(true, { clearValue: false });
    balanceNoteField()?.focus();
}

export function erpCalculateRemaining(): void {
    const totalEl = document.getElementById('erp-items-total');
    const remainingEl = document.getElementById('erp-remaining-amount');
    if (!totalEl || !remainingEl) return;
    const totals = showItemsTotal(totalEl, erpSumItemsSubtotal());
    remainingEl.textContent = totals.final_amount > 0 ? erpFormatMoneyKRW(totals.final_amount) : '0원';
}

/** 품목의 금액 칸도 다른 금액 칸처럼 쉼표와 '원'을 붙인다. PC 와 모바일이 같다. */
export function erpBindPriceInput(inputEl: Input | null): void {
    if (!inputEl) return;
    erpBindAmountInput(
        inputEl,
        function () {
            return erpCoerceAmount(inputEl.value);
        },
        erpRecalcItemsTotal
    );
}

export function erpBindAllPriceInputs(scope?: ParentNode | null): void {
    const root = scope || document;
    root.querySelectorAll<Input>('[data-erp="price"]').forEach(function (inp) {
        erpBindPriceInput(inp);
    });
}

export function bindErpFreeInputTextField(): void {
    const freeInputTextEl = document.getElementById('erp-free-input-text');
    if (!freeInputTextEl || freeInputTextEl.dataset.erpFreeInputTextBound === '1') return;
    freeInputTextEl.dataset.erpFreeInputTextBound = '1';
    freeInputTextEl.addEventListener('input', erpCalculateRemaining);
    freeInputTextEl.addEventListener('change', erpCalculateRemaining);
}

declare global {
    interface Window {
        __ERP_BALANCE_NOTE_BOUND?: boolean;
    }
}

/** 잔금 메모 단추를 문서에서 한 번만 묶는다. */
export function bindErpBalanceNoteControls(): void {
    if (window.__ERP_BALANCE_NOTE_BOUND) return;
    window.__ERP_BALANCE_NOTE_BOUND = true; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    document.getElementById('erp-balance-note-toggle')?.addEventListener('click', function () {
        erpToggleBalanceNoteSection();
    });
}
