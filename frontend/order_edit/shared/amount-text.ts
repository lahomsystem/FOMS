/** 금액 칸의 글을 읽고 보여 줄 글로 바꾼다. */
import { erpCoerceAmount } from './amounts';

export const erpFormatMoneyKRW =
    window.erpFormatMoneyKRW ||
    function erpFormatMoneyKRW(num) {
        const n = Number(num);
        if (!Number.isFinite(n)) return "0원";
        return Math.round(n).toLocaleString("ko-KR") + "원";
    };

export const erpParseDepositValue =
    window.erpParseDepositValue ||
    function erpParseDepositValue() {
        const el = document.getElementById("erp-deposit-amount");
        if (!el) return 0;
        return erpCoerceAmount(el.value);
    };

export const erpParseDiscountValue =
    window.erpParseDiscountValue ||
    function erpParseDiscountValue() {
        const el = document.getElementById("erp-discount-amount");
        if (!el) return 0;
        return erpCoerceAmount(el.value);
    };

export const erpParseFreeInputLabelText =
    window.erpParseFreeInputLabelText ||
    function erpParseFreeInputLabelText() {
        const el = document.getElementById("erp-free-input-text");
        if (!el) return "";
        return String(el.value || "").trim();
    };

export const erpParseFreeInputAmountFromField =
    window.erpParseFreeInputAmountFromField ||
    function erpParseFreeInputAmountFromField() {
        const el = document.getElementById("erp-free-input-amount");
        if (!el) return 0;
        return erpCoerceAmount(el.value);
    };

export const erpSplitFreeInputForForm =
    window.erpSplitFreeInputForForm ||
    function erpSplitFreeInputForForm(stored) {
        const raw = String(stored || "").trim();
        if (!raw) return { text: "", amount: 0 };
        const lines = raw.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
        let first = "";
        for (let i = 0; i < lines.length; i += 1) {
            const line = String(lines[i] || "").trim();
            if (line) {
                first = line;
                break;
            }
        }
        if (!first) return { text: "", amount: 0 };
        const colonMatch = first.match(/^(.+?)[:：]\s*(.+)$/);
        if (colonMatch) {
            return {
                text: colonMatch[1].trim(),
                amount: erpCoerceAmount(colonMatch[2]),
            };
        }
        const asAmount = erpCoerceAmount(first);
        if (asAmount > 0 && String(first).replace(/[^0-9]/g, "").length >= String(asAmount).length) {
            return { text: "", amount: asAmount };
        }
        return { text: first, amount: 0 };
    };

export const erpBuildFreeInputStoredValue =
    window.erpBuildFreeInputStoredValue ||
    function erpBuildFreeInputStoredValue() {
        const label = erpParseFreeInputLabelText();
        const amount = erpParseFreeInputAmountFromField();
        if (!label && amount <= 0) return "";
        if (!label) return erpFormatDepositDisplay(amount);
        if (amount <= 0) return label;
        return label + " : " + Math.round(amount).toLocaleString("ko-KR");
    };

/** 변환/PUSH용: `항목 : 120,000` → `항목 : 120,000원` (저장값은 원 미포함 유지). */
export const erpFormatFreeInputForConversion =
    window.erpFormatFreeInputForConversion ||
    function erpFormatFreeInputForConversion(value) {
        const raw = String(value ?? '').trim();
        if (!raw) return '';
        return raw
            .replace(/\r\n/g, '\n')
            .replace(/\r/g, '\n')
            .split('\n')
            .map(erpFormatFreeInputForConversionLine)
            .filter(function (line) {
                return !!line;
            })
            .join('\n');
    };

function erpFormatFreeInputForConversionLine(line) {
    const trimmed = String(line || '').trim();
    if (!trimmed) return '';
    const colonMatch = trimmed.match(/^(.+?)[:：]\s*(.+)$/);
    if (colonMatch) {
        const label = colonMatch[1].trim();
        const amountPart = colonMatch[2].trim();
        if (/원$/.test(amountPart)) {
            return label + ' : ' + amountPart;
        }
        const amount = erpCoerceAmount(amountPart);
        if (amount > 0) {
            return label + ' : ' + erpFormatMoneyKRW(amount);
        }
        return trimmed;
    }
    if (/원$/.test(trimmed)) {
        return trimmed;
    }
    const asAmount = erpCoerceAmount(trimmed);
    if (asAmount > 0) {
        return erpFormatMoneyKRW(asAmount);
    }
    return trimmed;
}

export const erpParseFreeInputText =
    window.erpParseFreeInputText ||
    function erpParseFreeInputText() {
        return erpBuildFreeInputStoredValue();
    };

export const erpFormatDepositDisplay =
    window.erpFormatDepositDisplay ||
    function erpFormatDepositDisplay(num) {
        if (num == null || !Number.isFinite(num) || num < 0) return "0원";
        return num === 0 ? "0원" : num.toLocaleString("ko-KR") + "원";
    };
