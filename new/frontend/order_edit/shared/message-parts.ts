/** 보낼 글에 줄과 금액을 붙이는 작은 일. */
import { erpFormatFreeInputForConversion, erpFormatMoneyKRW } from './amount-text';
import { erpCoerceAmount } from './amounts';
import type { AmountValue } from './types';
import { erpBoolConfirmed } from './words';

export function erpHasConversionTextValue(value: string | null | undefined): boolean {
    return String(value ?? '').trim().length > 0;
}

/** `이름 : 값` 한 줄을 붙인다. 값이 여러 줄이면 빈 줄을 빼고 아래에 잇는다. */
export function erpAppendConversionTextLine(text: string, label: string, value: string | null | undefined): string {
    const raw = String(value ?? '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    const trimmed = raw.trim();
    if (!trimmed) return text;
    if (!trimmed.includes('\n')) {
        return text + `${label} : ${trimmed}\n`;
    }
    const [first = '', ...rest] = trimmed.split('\n');
    let out = text + `${label} : ${first.trim()}\n`;
    for (const one of rest) {
        const line = one.trim();
        if (line) out += `${line}\n`;
    }
    return out;
}

export function erpAppendConversionExtraInputLine(text: string, value: string | null | undefined): string {
    return erpAppendConversionTextLine(text, '추가 입력', value);
}

export function erpAppendConversionFreeInputBlock(text: string, value: string | null | undefined): string {
    const formatted = erpFormatFreeInputForConversion(value);
    if (!formatted) return text;
    const withSuffix = formatted
        .split('\n')
        .map(function (line) { return line ? `${line}(총견적 포함)` : line; })
        .join('\n');
    return text + `${withSuffix}\n`;
}

export function erpReadItemFieldValue(row: Element | null, key: string): string {
    if (!row || !key) return '';
    const el = row.querySelector<HTMLInputElement>(`:scope [data-erp="${key}"]`);
    return el ? String(el.value || '') : '';
}

export function erpAppendConversionMoneyLine(text: string, label: string, amount: AmountValue, suffix?: string): string {
    const n = erpCoerceAmount(amount);
    if (n <= 0) return text;
    return text + `${label} : ${erpFormatMoneyKRW(n)}${suffix || ''}\n`;
}

/** 화면의 잔금 단추가 확인으로 켜져 있거나 저장된 주문의 잔금이 확인됐는지 본다. */
export function erpIsBalancePaymentConfirmed(): boolean {
    const btn = document.querySelector<HTMLElement>('.erp-payment-confirm-btn[data-payment-type="balance"]');
    if (btn) {
        if (btn.dataset.confirmed === '1') return true;
        const icon = btn.querySelector('img.erp-custom-payment-icon');
        if (icon && icon.classList.contains('erp-custom-payment-confirmed')) return true;
    }
    return erpBoolConfirmed(window.__erpLastStructuredData?.payment?.balance_confirmed);
}

export function erpSliceConversionTextForChannelPush(text: string | null | undefined): string {
    const raw = String(text ?? '').trim();
    if (!raw) return '';
    // 맨 위의 ★★ 표시는 방에도 그대로 보낸다. 실측 날짜와 시각, 특이사항은 시공하는 사람에게 필요 없어 뺀다.
    // 실측방으로 보낼 때는 이 함수를 거치지 않아 모두 나간다.
    const hasFactory2Stars = raw.split('\n').some((line) => /^\s*★★\s*$/.test(line));
    const body = raw
        .split('\n')
        .filter((line) => !/^\s*★★\s*$/.test(line) && !/^\s*실측일\s*:/.test(line) && !/^\s*시\s*간\s*:/.test(line)
            && !/^\s*(실측|주소|연락처) 특이사항\s*:/.test(line))
        .join('\n')
        .replace(/^\n+/, '')
        .trim();
    if (!hasFactory2Stars) return body;
    if (!body) return '★★';
    return `★★\n${body}`;
}

/**
 * 저장된 날짜를 보내는 글에 쓰는 '8월 14일' 꼴로 바꾼다. 쉼표로 이은 여러 날도 받고,
 * 날짜로 읽히지 않는 것은 적힌 그대로 둔다.
 */
export function erpFormatConversionDateToKorean(dateStr: string | null | undefined): string {
    if (!dateStr) return '';
    const single = (s: string): string => {
        const t = s.trim();
        const match = t.match(/^(\d{4})-(\d{2})-(\d{2})$/);
        return match ? `${Number(match[2])}월 ${Number(match[3])}일` : t;
    };
    const parts = String(dateStr).split(',').map(single).filter(Boolean);
    return parts.length ? parts.join(', ') : dateStr;
}
