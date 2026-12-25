/** 금액 칸에 쉼표와 원을 붙이고 합계를 다시 셈한다. */
import { erpFormatDepositDisplay, erpFormatMoneyKRW, erpParseDepositValue, erpParseDiscountValue } from './amount-text';
import { erpBuildTotals, erpCoerceAmount, erpParseFreeInputAmount } from './amounts';

/** 금액 input 공통: 입력 시 천단위 쉼표 + '원' suffix, backspace는 suffix 앞 숫자부터 삭제. */
export const erpBindAmountInput =
    window.erpBindAmountInput ||
    function erpBindAmountInput(inputEl, parseFn, onRecalc) {
        if (!inputEl || inputEl.dataset.erpAmountBound === '1') return;
        inputEl.dataset.erpAmountBound = '1';
        const recalc = typeof onRecalc === 'function' ? onRecalc : erpCalculateRemaining;

        // iOS Safari 는 값 재대입 직후 caret 을 끝('원' 뒤)으로 되돌리는 경우가 있어
        // 다음 프레임에 한 번 더 확인해 바로잡는다.
        function applyAmountCaret(el, pos) {
            if (!el || typeof el.setSelectionRange !== 'function') return;
            try {
                el.setSelectionRange(pos, pos);
            } catch (_e) {
                return; /* 포커스 밖 — 복원 실패는 무해 */
            }
            if (typeof window.requestAnimationFrame !== 'function') return;
            window.requestAnimationFrame(function () {
                if (document.activeElement !== el || el.selectionStart === pos) return;
                try {
                    el.setSelectionRange(pos, pos);
                } catch (_e2) {
                    /* 무해 */
                }
            });
        }
        function setAmountCaretBeforeSuffix(el) {
            if (!el || typeof el.setSelectionRange !== 'function' || !String(el.value || '').endsWith('원')) return;
            applyAmountCaret(el, Math.max(0, String(el.value || '').length - 1));
        }
        // 재포맷 후 caret 을 '끝에서부터의 오프셋'으로 보존한다(중간 자릿수 수정 시 끝으로
        // 튀지 않게). 하한 1 이라 접미사 '원' 뒤로는 가지 않는다.
        function restoreAmountCaret(el, prevValue, prevCaret, formatted) {
            const caret = prevCaret == null ? prevValue.length : prevCaret;
            const fromEnd = Math.max(1, prevValue.length - caret);
            applyAmountCaret(el, Math.max(0, formatted.length - fromEnd));
        }
        function deleteErpAmountDigitBeforeSuffix(el) {
            const value = String(el.value || '');
            const start = el.selectionStart;
            const end = el.selectionEnd;
            if (!value.endsWith('원') || start == null || end == null || start !== end || start !== value.length) {
                return false;
            }
            const raw = value.replace(/[^0-9]/g, '');
            if (!raw) return false;
            const nextRaw = raw.slice(0, -1);
            el.value = nextRaw ? erpFormatDepositDisplay(parseInt(nextRaw, 10)) : '';
            setAmountCaretBeforeSuffix(el);
            recalc();
            return true;
        }
        inputEl.addEventListener('keydown', function (event) {
            if (event.key !== 'Backspace') return;
            if (deleteErpAmountDigitBeforeSuffix(this)) event.preventDefault();
        });
        inputEl.addEventListener('beforeinput', function (event) {
            if (event.inputType !== 'deleteContentBackward') return;
            if (deleteErpAmountDigitBeforeSuffix(this)) event.preventDefault();
        });
        inputEl.addEventListener('input', function () {
            const prevValue = String(this.value || '');
            const prevCaret = this.selectionStart;
            const raw = prevValue.replace(/[^0-9]/g, '');
            if (!raw) {
                if (this.value !== '') this.value = '';
                recalc();
                return;
            }
            const num = parseInt(raw, 10);
            const formatted = erpFormatDepositDisplay(num);
            if (this.value !== formatted) this.value = formatted;
            restoreAmountCaret(this, prevValue, prevCaret, formatted);
            recalc();
        });
        inputEl.addEventListener('change', function () {
            const num = typeof parseFn === 'function' ? parseFn() : erpCoerceAmount(this.value);
            this.value = erpFormatDepositDisplay(num);
            recalc();
        });
    };

export const erpSumItemsSubtotal =
    window.erpSumItemsSubtotal ||
    function erpSumItemsSubtotal(scope) {
        const root = scope || document.getElementById('erp-items');
        if (!root) return 0;
        let sum = 0;
        root.querySelectorAll('[data-erp="price"]').forEach(function (inp) {
            const digits = String(inp.value || '').replace(/[^0-9]/g, '');
            if (digits) sum += parseInt(digits, 10);
        });
        return sum;
    };

export function erpRecalcItemsTotal() {
    const itemsWrap = document.getElementById('erp-items');
    const totalEl = document.getElementById('erp-items-total');
    const discountSection = document.getElementById('erp-discount-section');
    const remainingSection = document.getElementById('erp-remaining-section');
    const freeInputSection = document.getElementById('erp-free-input-section');
    const cashReceiptSection = document.getElementById('erp-cash-receipt-section');
    const balanceNoteToggleRow = document.getElementById('erp-balance-note-toggle-row');
    const balanceNoteSection = document.getElementById('erp-balance-note-section');
    if (!itemsWrap || !totalEl) return;
    const sum = erpSumItemsSubtotal(itemsWrap);
    const totals = erpBuildTotals(sum, erpParseDepositValue(), erpParseDiscountValue(), erpParseFreeInputAmount());
    totalEl.textContent = erpFormatMoneyKRW(totals.shipping_price);
    totalEl.dataset.itemsSubtotal = String(sum);
    if (window.ErpItemsMasterDetail?.syncRailTotal) {
        window.ErpItemsMasterDetail.syncRailTotal();
    }
    const showAmountRows = sum > 0 && Number.isFinite(sum);
    if (discountSection) {
        discountSection.style.display = showAmountRows ? '' : 'none';
    }
    if (remainingSection) {
        remainingSection.style.display = showAmountRows ? '' : 'none';
    }
    if (freeInputSection) {
        freeInputSection.style.display = showAmountRows ? '' : 'none';
    }
    if (cashReceiptSection) {
        cashReceiptSection.style.display = showAmountRows ? '' : 'none';
    }
    if (balanceNoteToggleRow) {
        balanceNoteToggleRow.hidden = !showAmountRows;
    }
    if (balanceNoteSection) {
        if (!showAmountRows) {
            balanceNoteSection.hidden = true;
        } else {
            balanceNoteSection.hidden = !erpIsBalanceNoteSectionOpen();
        }
    }
    erpUpdateBalanceNoteToggleUi();
    erpCalculateRemaining();
}

function erpIsBalanceNoteSectionOpen() {
    const section = document.getElementById('erp-balance-note-section');
    if (!section) return false;
    return section.dataset.erpOpen === '1';
}

export function erpSetBalanceNoteSectionOpen(open, opts) {
    opts = opts || {};
    const section = document.getElementById('erp-balance-note-section');
    if (!section) return;
    section.dataset.erpOpen = open ? '1' : '0';
    section.hidden = !open;
    if (!open && opts.clearValue !== false) {
        const noteEl = document.getElementById('erp-balance-note');
        if (noteEl) noteEl.value = '';
    }
    erpUpdateBalanceNoteToggleUi();
}

function erpUpdateBalanceNoteToggleUi() {
    const toggleBtn = document.getElementById('erp-balance-note-toggle');
    if (!toggleBtn) return;
    const open = erpIsBalanceNoteSectionOpen();
    toggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    toggleBtn.textContent = open ? '−' : '+';
    toggleBtn.title = open ? '잔금 메모 삭제' : '잔금 메모 추가';
    toggleBtn.setAttribute('aria-label', toggleBtn.title);
}

export function erpToggleBalanceNoteSection() {
    if (erpIsBalanceNoteSectionOpen()) {
        erpSetBalanceNoteSectionOpen(false, { clearValue: true });
        return;
    }
    erpSetBalanceNoteSectionOpen(true, { clearValue: false });
    const noteEl = document.getElementById('erp-balance-note');
    if (noteEl && typeof noteEl.focus === 'function') {
        noteEl.focus();
    }
}

export function erpCalculateRemaining() {
    const totalEl = document.getElementById('erp-items-total');
    const remainingEl = document.getElementById('erp-remaining-amount');
    if (!totalEl || !remainingEl) return;
    const itemsSubtotal = erpSumItemsSubtotal();
    const totals = erpBuildTotals(
        itemsSubtotal,
        erpParseDepositValue(),
        erpParseDiscountValue(),
        erpParseFreeInputAmount()
    );
    totalEl.textContent = erpFormatMoneyKRW(totals.shipping_price);
    totalEl.dataset.itemsSubtotal = String(itemsSubtotal);
    if (window.ErpItemsMasterDetail?.syncRailTotal) {
        window.ErpItemsMasterDetail.syncRailTotal();
    }
    remainingEl.textContent = totals.final_amount > 0 ? erpFormatMoneyKRW(totals.final_amount) : '0원';
}

/** 항목 금액 `[data-erp="price"]` — PC·모바일 동일 천단위 쉼표 포맷. */
export const erpBindPriceInput =
    window.erpBindPriceInput ||
    function erpBindPriceInput(inputEl) {
        if (!inputEl) return;
        erpBindAmountInput(
            inputEl,
            function () {
                return erpCoerceAmount(inputEl.value);
            },
            erpRecalcItemsTotal
        );
    };

export const erpBindAllPriceInputs =
    window.erpBindAllPriceInputs ||
    function erpBindAllPriceInputs(scope) {
        const root = scope || document;
        root.querySelectorAll('[data-erp="price"]').forEach(function (inp) {
            erpBindPriceInput(inp);
        });
    };

export function bindErpFreeInputTextField() {
    const freeInputTextEl = document.getElementById('erp-free-input-text');
    if (!freeInputTextEl || freeInputTextEl.dataset.erpFreeInputTextBound === '1') return;
    freeInputTextEl.dataset.erpFreeInputTextBound = '1';
    freeInputTextEl.addEventListener('input', erpCalculateRemaining);
    freeInputTextEl.addEventListener('change', erpCalculateRemaining);
}

export function bindErpBalanceNoteControls() {
    if (window.__ERP_BALANCE_NOTE_BOUND) return;
    window.__ERP_BALANCE_NOTE_BOUND = true;
    const toggleBtn = document.getElementById('erp-balance-note-toggle');
    if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
            erpToggleBalanceNoteSection();
        });
    }
}
