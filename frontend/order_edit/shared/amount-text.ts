/** 금액 칸의 글을 읽고 보여 줄 글로 바꾼다. */
import { ask } from '../../shell/hub';
import { erpCoerceAmount } from './amounts';
import type { ExtraItems } from './types';

/** `항목 : 금액` 한 줄에서 앞은 항목, 뒤는 금액이다. */
const LABEL_AND_AMOUNT = /^(.+?)[:：]\s*(.+)$/;

const field = (id: string): HTMLInputElement | null => document.querySelector<HTMLInputElement>(`#${id}`);

export function erpFormatMoneyKRW(num: number | string | null | undefined): string {
    const n = Number(num);
    if (!Number.isFinite(n)) return "0원";
    return Math.round(n).toLocaleString("ko-KR") + "원";
}

export function erpParseDepositValue(): number {
    const el = field("erp-deposit-amount");
    if (!el) return 0;
    return erpCoerceAmount(el.value);
}

export function erpParseDiscountValue(): number {
    const el = field("erp-discount-amount");
    if (!el) return 0;
    return erpCoerceAmount(el.value);
}

export function erpParseFreeInputLabelText(): string {
    const el = field("erp-free-input-text");
    if (!el) return "";
    return String(el.value || "").trim();
}

export function erpParseFreeInputAmountFromField(): number {
    const el = field("erp-free-input-amount");
    if (!el) return 0;
    return erpCoerceAmount(el.value);
}

export function erpSplitFreeInputForForm(stored: string | null | undefined): { text: string; amount: number } {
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
    const colonMatch = LABEL_AND_AMOUNT.exec(first);
    if (colonMatch) {
        const [, label = '', amount = ''] = colonMatch;
        return { text: label.trim(), amount: erpCoerceAmount(amount) };
    }
    const asAmount = erpCoerceAmount(first);
    if (asAmount > 0 && String(first).replace(/[^0-9]/g, "").length >= String(asAmount).length) {
        return { text: "", amount: asAmount };
    }
    return { text: first, amount: 0 };
}

/** 자유 입력 칸과 그 아래 추가 항목을 저장할 글 하나로 잇는다. 항목마다 한 줄이다. */
export function erpBuildFreeInputStoredValue(): string {
    return [firstFreeInputLine(), ask<ExtraItems>('erpExtraItems')?.text()].filter(Boolean).join('\n');
}

function firstFreeInputLine(): string {
    const label = erpParseFreeInputLabelText();
    const amount = erpParseFreeInputAmountFromField();
    if (!label && amount <= 0) return "";
    if (!label) return erpFormatDepositDisplay(amount);
    if (amount <= 0) return label;
    return label + " : " + Math.round(amount).toLocaleString("ko-KR");
}

/** 보낼 글에는 `항목 : 120,000` 을 `항목 : 120,000원` 으로 바꿔 넣는다. 저장하는 값에는 '원'을 붙이지 않는다. */
export function erpFormatFreeInputForConversion(value: string | number | null | undefined): string {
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
}

function erpFormatFreeInputForConversionLine(line: string): string {
    const trimmed = String(line || '').trim();
    if (!trimmed) return '';
    const colonMatch = LABEL_AND_AMOUNT.exec(trimmed);
    if (colonMatch) {
        const [, labelPart = '', valuePart = ''] = colonMatch;
        const label = labelPart.trim();
        const amountPart = valuePart.trim();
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

export function erpParseFreeInputText(): string {
    return erpBuildFreeInputStoredValue();
}

export function erpFormatDepositDisplay(num: number | null | undefined): string {
    if (num == null || !Number.isFinite(num) || num < 0) return "0원";
    return num === 0 ? "0원" : num.toLocaleString("ko-KR") + "원";
}
