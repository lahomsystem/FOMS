/** 보낼 글에 줄과 금액을 붙이는 작은 일. */
import { erpFormatFreeInputForConversion, erpFormatMoneyKRW } from './amount-text';
import { erpCoerceAmount } from './amounts';
import { _erpBoolConfirmed } from './words';

// ============================================
// ERP Order: Text Conversion (기존주문 변환)
// ============================================
export function erpHasConversionTextValue(value) {
    return String(value ?? '').trim().length > 0;
}

export function erpAppendConversionTextLine(text, label, value) {
    const raw = String(value ?? '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    const trimmed = raw.trim();
    if (!trimmed) return text;
    if (!trimmed.includes('\n')) {
        return text + `${label} : ${trimmed}\n`;
    }
    const lines = trimmed.split('\n');
    let out = text + `${label} : ${(lines[0] || '').trim()}\n`;
    for (let i = 1; i < lines.length; i += 1) {
        const line = lines[i].trim();
        if (line) out += `${line}\n`;
    }
    return out;
}

export function erpAppendConversionExtraInputLine(text, value) {
    const raw = String(value ?? '').trim();
    if (!raw) return text;
    const lines = raw.replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n');
    const first = (lines[0] || '').trim();
    if (!first) return text;
    let out = text + `추가 입력 : ${first}\n`;
    for (let i = 1; i < lines.length; i += 1) {
        const line = lines[i].trim();
        if (line) out += `${line}\n`;
    }
    return out;
}

export function erpAppendConversionFreeInputBlock(text, value) {
    const formatted = erpFormatFreeInputForConversion(value);
    if (!formatted) return text;
    const withSuffix = formatted
        .split('\n')
        .map(function (line) { return line ? `${line}(총견적 포함)` : line; })
        .join('\n');
    return text + `${withSuffix}\n`;
}

export function erpReadItemFieldValue(row, key) {
    if (!row || !key) return '';
    const el = row.querySelector(`:scope [data-erp="${key}"]`);
    return el ? String(el.value || '') : '';
}

export function erpAppendConversionMoneyLine(text, label, amount, suffix) {
    const n = erpCoerceAmount(amount);
    if (n <= 0) return text;
    const tail = suffix ? String(suffix) : '';
    return text + `${label} : ${erpFormatMoneyKRW(n)}${tail}\n`;
}

export const _erpIsBalancePaymentConfirmed =
    window._erpIsBalancePaymentConfirmed ||
    function _erpIsBalancePaymentConfirmed() {
        const btn = document.querySelector(
            '.erp-payment-confirm-btn[data-payment-type="balance"]'
        );
        if (btn) {
            if (btn.dataset.confirmed === '1') return true;
            const icon = btn.querySelector('img.erp-custom-payment-icon');
            if (icon && icon.classList.contains('erp-custom-payment-confirmed')) return true;
        }
        const pay = window.__erpLastStructuredData && window.__erpLastStructuredData.payment;
        return _erpBoolConfirmed(pay && pay.balance_confirmed);
    };

export function erpSliceConversionTextForChannelPush(text) {
    const raw = String(text ?? '').trim();
    if (!raw) return '';
    // 라홈시스템(factory2) ★★는 채널톡에도 유지.
    // 실측일/시간 헤더와 실측·주소·연락처 특이사항은 제거 — 시공에 필요 없는 실측용 정보다.
    // 실측방(measure_room) PUSH 는 이 함수를 거치지 않으므로 그쪽에는 그대로 나간다.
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
 * ISO 날짜(YYYY-MM-DD, 콤마 다중 허용)를 변환/푸시 공통 한글 포맷으로 바꾼다.
 * 변환 텍스트와 AS PUSH 본문이 같은 표기(`8월 14일`)를 쓰도록 하는 SSOT.
 *
 * @param {string} dateStr 'YYYY-MM-DD' 또는 콤마로 이어진 다중 날짜
 * @returns {string} '8월 14일' 형태(파싱 실패 시 원문 그대로)
 */
export function erpFormatConversionDateToKorean(dateStr) {
    if (!dateStr) return '';
    const single = (s) => {
        const t = String(s).trim();
        const match = t.match(/^(\d{4})-(\d{2})-(\d{2})$/);
        if (match) {
            const m = parseInt(match[2], 10);
            const d = parseInt(match[3], 10);
            return `${m}월 ${d}일`;
        }
        return t || '';
    };
    const parts = String(dateStr).split(',').map(s => single(s)).filter(Boolean);
    return parts.length ? parts.join(', ') : dateStr;
}
